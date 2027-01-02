"""Reads the chosen entities, goes through the rules every 10 seconds, has them followed and counts the energy."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from math import isfinite
import time as clock

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_UNIT_OF_MEASUREMENT,
    PERCENTAGE,
    STATE_OFF,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfPower,
)
from homeassistant.core import CALLBACK_TYPE, HassJob, HomeAssistant, State, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util
from homeassistant.util.unit_conversion import ElectricCurrentConverter, ElectricPotentialConverter, PowerConverter

from .const import (
    BATTERY_INVERTED,
    BATTERY_KWH,
    BATTERY_LEVEL,
    BATTERY_POWER,
    BATTERY_VOLTAGE,
    CAUTIOUS_LEVEL,
    CHARGE_CURRENT,
    CHARGE_LIMIT,
    DEVICES,
    DISCHARGE_CURRENT,
    ENTITY,
    GRID_INVERTED,
    GRID_POWER,
    HEATERS_FIRST,
    HOURS_FROM,
    HOURS_TO,
    HOUSE_POWER,
    INVERTER_W,
    KEY,
    NOT_SOLD,
    POWER_ENTITY,
    POWER_W,
    SOLAR_POWER,
    STEP_SECONDS,
    SURPLUS,
    UPS_LEVEL,
)
from .control import Control
from .link import Link
from .rules import Flows, Heater, House, Readings, Watcher, flows, grid_from_rest

type CreavisionConfigEntry = ConfigEntry[Hub]

HOLD_SECONDS = 120  # a reading that goes missing keeps its last value this long
FROZEN = timedelta(minutes=10)  # with no report of any reading for this long, the numbers are old
LEVEL_POINTS = 5  # a battery percent without a report while this much went in or out is old too
LONGEST_STEP = 60  # longer pauses are not counted as energy

CONVERTERS = {
    UnitOfPower.WATT: PowerConverter,
    UnitOfElectricCurrent.AMPERE: ElectricCurrentConverter,
    UnitOfElectricPotential.VOLT: ElectricPotentialConverter,
}


def number(state: State | None, unit: str) -> float | None:
    """Return a state as a number in the unit, or None when it has none."""
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    try:
        value = float(state.state)
    except ValueError:
        return None
    if not isfinite(value):
        return None
    given = state.attributes.get(ATTR_UNIT_OF_MEASUREMENT)
    converter = CONVERTERS.get(unit)
    if converter and given and given != unit:
        if given not in converter.VALID_UNITS:
            return None
        return converter.convert(value, given, unit)
    return value


def read(hass: HomeAssistant, options: dict) -> tuple[Readings, set[str]]:
    """Read the house now. Also returns which readings are missing."""

    def get(name: str, unit: str) -> float | None:
        return number(hass.states.get(options[name]), unit) if options.get(name) else None

    watt = UnitOfPower.WATT
    r = Readings(solar=get(SOLAR_POWER, watt), house=get(HOUSE_POWER, watt), level=get(BATTERY_LEVEL, PERCENTAGE))
    r.voltage = get(BATTERY_VOLTAGE, UnitOfElectricPotential.VOLT)
    if options.get(BATTERY_POWER):
        r.battery = get(BATTERY_POWER, watt)
    else:
        charge = get(CHARGE_CURRENT, UnitOfElectricCurrent.AMPERE)
        discharge = get(DISCHARGE_CURRENT, UnitOfElectricCurrent.AMPERE) if options.get(DISCHARGE_CURRENT) else 0.0
        if None not in (charge, discharge, r.voltage):
            r.battery = (charge - abs(discharge)) * r.voltage
    if r.battery is not None and options.get(BATTERY_INVERTED):
        r.battery = -r.battery
    missing = {
        name
        for name, value in (
            (SOLAR_POWER, r.solar),
            (HOUSE_POWER, r.house),
            (BATTERY_LEVEL, r.level),
            (BATTERY_POWER, r.battery),
        )
        if value is None
    }
    if options.get(GRID_POWER):
        r.grid = get(GRID_POWER, watt)
        if r.grid is None:
            missing.add(GRID_POWER)
        elif options.get(GRID_INVERTED):
            r.grid = -r.grid
    elif None not in (r.solar, r.house, r.battery):
        r.grid = grid_from_rest(r.solar, r.house, r.battery)
    return r, missing


def device_power(hass: HomeAssistant, device: dict) -> float:
    """What a device takes now: measured if it can be, else its usual power while it is on."""
    if device.get(POWER_ENTITY):
        return max(0.0, number(hass.states.get(device[POWER_ENTITY]), UnitOfPower.WATT) or 0.0)
    state = hass.states.get(device[ENTITY])
    if state is None or state.state in (STATE_OFF, STATE_UNAVAILABLE, STATE_UNKNOWN):
        return 0.0
    if state.attributes.get("hvac_action") in ("idle", "off", "fan"):
        return 0.0
    return float(device[POWER_W])


def _hours(device: dict) -> tuple[time, time] | None:
    start, end = (dt_util.parse_time(device.get(k) or "") for k in (HOURS_FROM, HOURS_TO))
    return (start, end) if start and end else None


@dataclass
class _Held:
    value: float
    at: float


class Hub:
    """The house as the integration sees it."""

    def __init__(self, hass: HomeAssistant, entry: CreavisionConfigEntry) -> None:
        """Prepare the rules from the settings."""
        self.hass = hass
        self.entry = entry
        self.options = dict(entry.options)
        o = self.options
        self.devices: list[dict] = o.get(DEVICES, [])
        surplus = o.get(SURPLUS, NOT_SOLD) if o.get(GRID_POWER) else NOT_SOLD  # only a meter tells what is sold
        self.watcher = Watcher(
            House(
                o[BATTERY_KWH],
                o[UPS_LEVEL],
                o[CAUTIOUS_LEVEL],
                o[INVERTER_W],
                o.get(CHARGE_LIMIT),
                sells=surplus != NOT_SOLD,
                heaters_first=surplus == HEATERS_FIRST,
            ),
            [Heater(d[KEY], d[POWER_W], d[ENTITY].startswith("climate."), _hours(d)) for d in self.devices],
        )
        self.link = Link(hass, entry)
        self.control = Control(self)
        self.readings = Readings()
        self.flows = Flows()
        self.missing: set[str] = set()
        self.drawn: dict[str, float] = {d[KEY]: 0.0 for d in self.devices}
        self.energy: dict[str, float] = {}
        self._held: dict[str, _Held] = {}
        self._level_report: datetime | None = None
        self._level_moved = 0.0  # points of the battery since that report
        self._last: float | None = None
        self._listeners: list[CALLBACK_TYPE] = []

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Take the first step and go on every 10 seconds. At a shutdown what was switched on goes off first."""
        self.step()
        ticks = async_track_time_interval(self.hass, self._tick, timedelta(seconds=STEP_SECONDS))
        shutdown = self.hass.async_add_shutdown_job(HassJob(self.control.async_close, "creavision put back"))

        def stop() -> None:
            ticks()
            shutdown()

        return stop

    @callback
    def async_listen(self, update: Callable[[], None]) -> CALLBACK_TYPE:
        """Call `update` after each step."""
        self._listeners.append(update)
        return lambda: self._listeners.remove(update)

    @callback
    def _tick(self, _now: datetime) -> None:
        self.step_now()

    @callback
    def step_now(self) -> None:
        """Take a step and show it."""
        self.step()
        for update in list(self._listeners):
            update()

    def step(self) -> None:
        """Read, count and decide."""
        now = clock.monotonic()
        dt = now - self._last if self._last is not None else 0
        self._last = now
        if 0 < dt <= LONGEST_STEP:
            self._count(dt / 3.6e6)
            self._average(dt)

        readings, missing = read(self.hass, self.options)
        self._distrust(dt, readings, missing)
        self._hold(now, readings, missing)
        self.readings, self.missing = readings, missing
        self.drawn = {d[KEY]: device_power(self.hass, d) for d in self.devices}
        self.flows = flows(readings) if None not in (readings.solar, readings.house, readings.battery) else Flows()
        self.watcher.planned = self.link.plan.level(dt_util.utcnow()) if self.link.plan else None
        local = dt_util.now()
        self.link.remind()
        self.control.prepare(now)
        self.watcher.step(now, local.time(), local.date(), readings, self.drawn)
        self.control.follow(now)

    def _distrust(self, dt: float, r: Readings, missing: set[str]) -> None:
        """Many sensors keep their last number when their source stops. Old numbers count as missing."""
        names = (SOLAR_POWER, HOUSE_POWER, BATTERY_POWER, CHARGE_CURRENT, BATTERY_VOLTAGE, BATTERY_LEVEL, GRID_POWER)
        states = [self.hass.states.get(self.options[n]) for n in names if self.options.get(n)]
        reports = [s.last_reported for s in states if s]
        if reports and dt_util.utcnow() - max(reports) >= FROZEN:
            r.solar = r.house = r.battery = r.grid = r.level = r.voltage = None
            missing |= {SOLAR_POWER, HOUSE_POWER, BATTERY_POWER, BATTERY_LEVEL}
            return
        level = self.hass.states.get(self.options[BATTERY_LEVEL])
        if level and level.last_reported != self._level_report:
            self._level_report, self._level_moved = level.last_reported, 0.0
        elif r.battery is not None and 0 < dt <= LONGEST_STEP:
            self._level_moved += r.battery * dt / 3.6e6 / self.options[BATTERY_KWH] * 100
        if r.level is not None and r.level >= 95:  # a full battery may take more without counting up
            self._level_moved = min(self._level_moved, 0.0)
        if r.level is not None and abs(self._level_moved) >= LEVEL_POINTS:
            r.level = None
            missing.add(BATTERY_LEVEL)

    def _hold(self, now: float, r: Readings, missing: set[str]) -> None:
        """Bridge short gaps with the last value."""
        names = {
            "solar": SOLAR_POWER, "house": HOUSE_POWER, "battery": BATTERY_POWER, "level": BATTERY_LEVEL,
            "grid": GRID_POWER,
        }  # fmt: skip
        for field, name in names.items():
            value = getattr(r, field)
            if value is not None:
                self._held[field] = _Held(value, now)
            elif (held := self._held.get(field)) and now - held.at < HOLD_SECONDS:
                setattr(r, field, held.value)
                missing.discard(name)

    def _count(self, kwh_per_watt: float) -> None:
        """Add the energy since the last step, from the powers of that step."""
        r, f = self.readings, self.flows
        house = max(r.house or 0, 0)
        heat = sum(self.drawn.values())
        powers = {
            "solar": max(r.solar or 0, 0),
            "house": house,
            "grid_import": max(r.grid or 0, 0),
            "grid_export": max(-(r.grid or 0), 0),
            "battery_charge": max(r.battery or 0, 0),
            "battery_discharge": max(-(r.battery or 0), 0),
            "sun_to_house": f.sun_to_house,
            "grid_to_house": f.grid_to_house,
            "heat_from_sun": min(heat, house) * f.sun_to_house / house if house else 0,
            **{f"device_{key}": watts for key, watts in self.drawn.items()},
        }
        for name, watts in powers.items():
            self.energy[name] = self.energy.get(name, 0.0) + watts * kwh_per_watt

    def _average(self, dt: float) -> None:
        """Count the time since the last step into the quarter of an hour that is sent to the account."""
        r = self.readings
        values = {
            "battery_pct": None if r.level is None else min(max(r.level, 0), 100),
            "sun_w": None if r.solar is None else max(r.solar, 0),
            "house_w": None if r.house is None else max(r.house, 0),
            "battery_w": r.battery,
            "grid_w": r.grid,
            "keep_pct": self.watcher.keep,
        }
        usual = {d[KEY]: d[POWER_W] for d in self.devices}
        at = dt_util.utcnow() - timedelta(seconds=dt)
        self.link.add(at, dt, values, self.watcher.full, self.drawn, usual)

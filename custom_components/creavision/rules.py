"""What each heater would do now, and why.

Plain Python without Home Assistant, so the rules can be tested alone. This version only watches: nothing here
switches anything. "Would run" is worked out against the real readings, and `Watcher.debt` counts the energy that the
heaters would have taken from the battery but did not.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import time

ABOVE_UPS = 5  # points above the UPS level before a heater may start
START_SPARE_H = 0.25  # a heater starts with this many hours of its energy to spare
SUN_SHARE = 0.9  # part of a heater's power that the charging sun must cover
BUYING_W = 100
BUYING_S = 60
BETWEEN_CHANGES_S = 120
INVERTER_SHARE = 0.8
SHORT_RUN_S = 600
FIRST_WAIT_S = 900
LONGEST_WAIT_S = 7200
CLIMATE_MIN_RUN_S = 600
FULL_LEVEL = 95
FULL_S = 300
QUIET_W = 50  # less than this is no real power, only noise
NOISE_W = 50
LEVEL_ESTIMATE_S = 6 * 3600

OFF = "off"
RUN = "would_run"
TRY = "would_try"


@dataclass
class House:
    """The settings of the house."""

    battery_kwh: float
    ups_level: float
    cautious_level: float
    inverter_w: float
    charge_limit_v: float | None = None


@dataclass
class Heater:
    """A device that could use spare sun. The order in the list is the importance."""

    key: str
    power_w: float
    climate: bool = False
    hours: tuple[time, time] | None = None

    def allowed(self, at: time) -> bool:
        """Whether this is within the allowed hours, which may pass midnight."""
        if not self.hours or self.hours[0] == self.hours[1]:
            return True
        start, end = self.hours
        return start <= at < end if start < end else at >= start or at < end


@dataclass
class Readings:
    """The house at this moment, in watts. The battery is positive while charging, the grid while buying."""

    solar: float | None = None
    house: float | None = None
    battery: float | None = None
    grid: float | None = None
    level: float | None = None
    voltage: float | None = None


@dataclass
class Flows:
    """Where the power goes now, in watts."""

    sun_to_house: float = 0
    sun_to_battery: float = 0
    sun_to_grid: float = 0
    battery_to_house: float = 0
    battery_to_grid: float = 0
    grid_to_house: float = 0
    grid_to_battery: float = 0


@dataclass
class Decision:
    """What a heater would do and the reason."""

    state: str = OFF
    reason: str = "starting"


@dataclass
class _Run:
    running: bool = False
    since: float = float("-inf")
    wait_until: float = float("-inf")
    wait: float = FIRST_WAIT_S


def grid_from_rest(solar: float, house: float, battery: float) -> float:
    """What must be bought when no meter tells. The inverter's own use looks the same, so a little is not counted."""
    grid = house - solar + battery
    return grid if grid > NOISE_W else 0.0


def flows(r: Readings) -> Flows:
    """Split the power. The sun feeds the house first, then the battery, then the grid."""
    solar, house = max(r.solar or 0, 0), max(r.house or 0, 0)
    charge, discharge = max(r.battery or 0, 0), max(-(r.battery or 0), 0)
    buy, sell = max(r.grid or 0, 0), max(-(r.grid or 0), 0)
    f = Flows()
    f.sun_to_house = min(solar, house)
    f.sun_to_battery = min(solar - f.sun_to_house, charge)
    f.sun_to_grid = min(solar - f.sun_to_house - f.sun_to_battery, sell)
    f.battery_to_house = min(discharge, house - f.sun_to_house)
    f.battery_to_grid = min(discharge - f.battery_to_house, sell - f.sun_to_grid)
    f.grid_to_house = min(buy, house - f.sun_to_house - f.battery_to_house)
    f.grid_to_battery = min(buy - f.grid_to_house, charge - f.sun_to_battery)
    return f


@dataclass
class Watcher:
    """Goes through the rules, one step at a time."""

    house: House
    heaters: list[Heater]
    debt: float = 0  # percent of the battery
    planned: float | None = None  # the plan's level to keep now
    full: bool = False  # the battery takes no more, so the inverter may be hiding sun
    level: float | None = None  # as used by the rules: read, or counted on for some hours
    decisions: dict[str, Decision] = field(default_factory=dict)
    _runs: dict[str, _Run] = field(default_factory=dict)
    _last: float | None = None
    _day: object = None
    _level_read: float = float("-inf")
    _buying_since: float | None = None
    _quiet_since: float | None = None
    _last_change: float = float("-inf")

    def __post_init__(self) -> None:
        """Start with every heater off."""
        self._runs = {h.key: _Run() for h in self.heaters}
        self.decisions = {h.key: Decision() for h in self.heaters}

    @property
    def keep(self) -> float:
        """The battery percent from which a heater may run. Without a plan it is the cautious level.

        It can be below the UPS level, even below zero, when the coming sun is more than enough.
        """
        return self.house.cautious_level if self.planned is None else self.planned

    @property
    def floor(self) -> float:
        """How low the battery may go with heaters: the level to keep, and never under the UPS level."""
        return max(self.keep, self.house.ups_level)

    @property
    def spare_kwh(self) -> float | None:
        """Energy in the battery that heaters may use."""
        if self.level is None:
            return None
        return max(0.0, self.level - self.floor) / 100 * self.house.battery_kwh

    def step(self, now: float, at: time, day: object, r: Readings, drawn: dict[str, float]) -> dict[str, Decision]:
        """Decide again. `now` counts seconds, `drawn` is what each heater really takes now, in watts."""
        dt = min(max(now - self._last, 0), 60) if self._last is not None else 0
        self._last = now
        if day != self._day:
            self._day, self.debt = day, 0.0
        self._follow_level(now, dt, r)

        if any(v is None for v in (r.solar, r.house, r.battery, r.grid)):
            self._buying_since = self._quiet_since = None
            self.full = False
            return self._all_off(now, "missing")

        real = sum(drawn.values())
        self._count_debt(dt, r, real)
        self._buying_since = (self._buying_since or now) if r.grid > BUYING_W else None
        self._quiet_since = (self._quiet_since or now) if abs(r.battery) < QUIET_W else None
        level = None if self.level is None else self.level - self.debt
        full = self.full = self._full(now, r)

        if level is not None and level <= self.house.ups_level:
            return self._all_off(now, "ups")
        self._stop(now, at, r, level, full)
        self._start(now, at, r, level, full, real)
        return self.decisions

    # ---- parts of a step

    def _follow_level(self, now: float, dt: float, r: Readings) -> None:
        if r.level is not None:
            self.level, self._level_read = r.level, now
        elif self.level is not None:
            if now - self._level_read > LEVEL_ESTIMATE_S or r.battery is None:
                self.level = None
            else:
                gained = r.battery * dt / 3.6e6 / self.house.battery_kwh * 100
                self.level = min(100.0, max(0.0, self.level + gained))

    def _count_debt(self, dt: float, r: Readings, real: float) -> None:
        if self.level is None or self.level >= FULL_LEVEL:
            return  # a full battery hides sun that would have covered it
        would = sum(h.power_w for h in self.heaters if self._runs[h.key].running)
        self.debt = max(0.0, self.debt + (would - real) * dt / 3.6e6 / self.house.battery_kwh * 100)

    def _full(self, now: float, r: Readings) -> bool:
        """Whether the battery takes no more, so the inverter may be hiding sun."""
        if r.solar < QUIET_W or r.battery < -QUIET_W or r.grid > BUYING_W:
            return False
        if self.level is not None and self.level >= FULL_LEVEL:
            return True
        limit = self.house.charge_limit_v
        at_limit = limit is not None and r.voltage is not None and r.voltage >= limit - 0.2
        return at_limit and self._quiet_since is not None and now - self._quiet_since >= FULL_S

    def _all_off(self, now: float, reason: str) -> dict[str, Decision]:
        for h in self.heaters:
            self._end(now, h, reason)
        return self.decisions

    def _end(self, now: float, h: Heater, reason: str) -> None:
        run = self._runs[h.key]
        if run.running:
            if now - run.since < SHORT_RUN_S:
                run.wait_until = now + run.wait
                run.wait = min(run.wait * 2, LONGEST_WAIT_S)
            else:
                run.wait = FIRST_WAIT_S
            run.running, run.since = False, now
            self._last_change = now
        self.decisions[h.key] = Decision(OFF, reason)

    def _stop(self, now: float, at: time, r: Readings, level: float | None, full: bool) -> None:
        for h in self.heaters:
            if self._runs[h.key].running and not h.allowed(at):
                self._end(now, h, "hours")
        buying = self._buying_since is not None and now - self._buying_since >= BUYING_S
        low = (level is None or level <= self.keep) and not full
        if not buying and not low:
            return
        for h in reversed(self.heaters):  # the least important first, one at a time
            run = self._runs[h.key]
            if not run.running:
                continue
            if low and not buying and h.climate and now - run.since < CLIMATE_MIN_RUN_S:
                continue
            self._end(now, h, "buying" if buying else "keep")
            self._buying_since = now if buying else None
            return

    def _start(self, now: float, at: time, r: Readings, level: float | None, full: bool, real: float) -> None:
        running = [h for h in self.heaters if self._runs[h.key].running]
        # what the sun has left for heaters: what charges the battery, plus what they really take already
        sun = r.battery + real - max(r.grid, 0)
        left = sun - sum(h.power_w for h in running)
        load = r.house - real + sum(h.power_w for h in running)
        for h in self.heaters:
            run = self._runs[h.key]
            if run.running:
                self.decisions[h.key] = Decision(
                    TRY if full and (level is None or level <= self.keep) else RUN, "spare"
                )
                if self.decisions[h.key].state == TRY:
                    self.decisions[h.key].reason = "full"
                continue
            state, reason = self._may_start(now, at, r, level, full, h, sun, left, load)
            if state == OFF:
                self.decisions[h.key] = Decision(OFF, reason)
                continue
            if now - self._last_change < BETWEEN_CHANGES_S:
                self.decisions[h.key] = Decision(OFF, "wait")
                continue
            run.running, run.since = True, now
            self._last_change = now
            self.decisions[h.key] = Decision(state, reason)
            left -= h.power_w
            load += h.power_w

    def _may_start(
        self,
        now: float,
        at: time,
        r: Readings,
        level: float | None,
        full: bool,
        h: Heater,
        sun: float,
        left: float,
        load: float,
    ) -> tuple[str, str]:
        if not h.allowed(at):
            return OFF, "hours"
        if level is not None and level < self.house.ups_level + ABOVE_UPS:
            return OFF, "ups"
        if r.grid > BUYING_W:
            return OFF, "buying"
        if load + h.power_w > INVERTER_SHARE * self.house.inverter_w:
            return OFF, "inverter"
        waiting = now < self._runs[h.key].wait_until
        spare = 0.0 if level is None else (level - self.keep) / 100 * self.house.battery_kwh * 1000
        if spare >= START_SPARE_H * h.power_w and left >= SUN_SHARE * h.power_w:
            return (OFF, "wait") if waiting else (RUN, "spare")
        if full:
            return (OFF, "wait") if waiting else (TRY, "full")
        if level is None:
            return OFF, "level"
        if spare < START_SPARE_H * h.power_w:
            return OFF, "keep"
        return OFF, "next" if sun >= SUN_SHARE * h.power_w else "sun"

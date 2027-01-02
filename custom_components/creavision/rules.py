"""What each heater does or would do now, and why.

Plain Python without Home Assistant, so the rules can be tested alone. Nothing here switches anything: control.py does,
for the devices in `Watcher.controlled`. The others are only watched. "Would run" is worked out against the real
readings, and `Watcher.debt` counts the energy that they would have taken from the battery but did not. The two groups
are decided apart, so that what a watched device would do never holds back a controlled one.
"""

from __future__ import annotations

from collections import deque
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
TRY_S = 120  # a heater tried for hidden sun gets this long before the battery must be at rest
QUIET_W = 50  # less than this is no real power, only noise
NOISE_W = 50
LEVEL_ESTIMATE_S = 6 * 3600
AVERAGE_S = 60  # what is left to sell is averaged over this long
SURPLUS_S = 120  # and must cover a heater for this long
SELLING_MIN_RUN_S = 300  # in a home that sells, a cloud does not end a run sooner

OFF = "off"
RUN = "would_run"
TRY = "would_try"
ON = "runs"  # a controlled device; the reason tells whether it is a try


@dataclass
class House:
    """The settings of the house."""

    battery_kwh: float
    ups_level: float
    cautious_level: float
    inverter_w: float
    charge_limit_v: float | None = None
    sells: bool = False  # what is left goes to the grid, so no sun is hidden
    heaters_first: bool = False  # in a home that sells: heaters come before the battery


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
    tried: bool = False
    asked: bool = False  # the person wanted this run
    since: float = float("-inf")
    wait_until: float = float("-inf")
    wait: float = FIRST_WAIT_S
    covered_since: float | None = None  # what would be sold covers it since then


@dataclass
class _Group:
    """The controlled heaters, or the ones that are only watched."""

    controlled: bool
    buying_since: float | None = None
    last_change: float = float("-inf")
    heaters: list[Heater] = field(default_factory=list)
    level: float | None = None
    real: float = 0  # what they really take now, in watts
    surplus: float = 0  # what would be sold without them, averaged, in watts
    short_since: float | None = None  # the surplus does not cover the running ones since then
    charge: float = 0  # how fast the battery charged while there was still something to sell
    _seen: deque[tuple[float, float]] = field(default_factory=deque)

    def average(self, now: float, watts: float) -> None:
        """Take one more value of the surplus."""
        self._seen.append((now, watts))
        while now - self._seen[0][0] >= AVERAGE_S:
            self._seen.popleft()
        self.surplus = sum(w for _, w in self._seen) / len(self._seen)

    def forget(self) -> None:
        """Start the surplus anew, after a gap in the readings."""
        self._seen.clear()
        self.surplus, self.short_since = 0, None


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
    controlled: set[str] = field(default_factory=set)  # these are really switched
    blocked: dict[str, str] = field(default_factory=dict)  # these stay off, and the reason
    forced: set[str] = field(default_factory=set)  # the person wants these on now
    decisions: dict[str, Decision] = field(default_factory=dict)
    _runs: dict[str, _Run] = field(default_factory=dict)
    _last: float | None = None
    _day: object = None
    _level_read: float = float("-inf")
    _quiet_since: float | None = None
    _groups: tuple[_Group, _Group] = field(default_factory=lambda: (_Group(True), _Group(False)))
    _were: set[str] = field(default_factory=set)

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

    def running(self, key: str) -> bool:
        """Whether a heater should be on now."""
        return self._runs[key].running

    def step(self, now: float, at: time, day: object, r: Readings, drawn: dict[str, float]) -> dict[str, Decision]:
        """Decide again. `now` counts seconds, `drawn` is what each heater really takes now, in watts."""
        dt = min(max(now - self._last, 0), 60) if self._last is not None else 0
        self._last = now
        if day != self._day:
            self._day, self.debt = day, 0.0
        self._follow_level(now, dt, r)
        for key in self.controlled ^ self._were:  # what it would have done is not what it does, so it starts anew
            self._runs[key] = _Run()
            self.decisions[key] = Decision()
        self._were = set(self.controlled)
        for group in self._groups:
            group.heaters = [h for h in self.heaters if (h.key in self.controlled) == group.controlled]

        if any(v is None for v in (r.solar, r.house, r.battery, r.grid)):
            self._quiet_since = None
            self.full = False
            for group in self._groups:
                group.buying_since = None
                group.forget()
                self._all_off(now, group, "missing")
            return self.decisions

        self._quiet_since = (self._quiet_since or now) if abs(r.battery) < QUIET_W else None
        full = self.full = self._full(now, r)
        for group in self._groups:
            # a controlled device that runs on its own or by hand is house use like any other
            ours = [h for h in group.heaters if not group.controlled or self._runs[h.key].running]
            group.real = sum(drawn.get(h.key, 0) for h in ours)
            group.buying_since = (group.buying_since or now) if r.grid > BUYING_W else None
            group.level = self.level
            self._follow_surplus(now, r, group, drawn)
            if not group.controlled:
                self._count_debt(dt, group, r)
                group.level = None if self.level is None else self.level - self.debt
            if group.level is not None and group.level <= self.house.ups_level:
                self._all_off(now, group, "ups")
                continue
            self._stop(now, at, r, group, full)
            self._start(now, at, r, group, full, drawn)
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

    def _takes(self, now: float, group: _Group, h: Heater, drawn: dict[str, float]) -> float:
        """What a running heater is counted with. One that has settled takes what it takes: a hot boiler nothing."""
        settled = group.controlled and now - self._runs[h.key].since >= TRY_S
        return drawn.get(h.key, 0) if settled else h.power_w

    def _follow_surplus(self, now: float, r: Readings, group: _Group, drawn: dict[str, float]) -> None:
        """Work out what would be sold if these heaters were off, and whether it covers the running ones."""
        if not self.house.sells:
            return
        running = [h for h in group.heaters if self._runs[h.key].running]
        if not (group.controlled and running) or r.grid < -QUIET_W:
            group.charge = max(r.battery, 0)
        left = -r.grid
        if self.house.heaters_first or r.battery < 0:
            left += r.battery
        if not self.house.heaters_first:  # with nothing left to sell, a heater slows the battery down
            left -= max(group.charge - max(r.battery, 0), 0)
        left = min(left, r.solar - r.house)  # never more than the sun gives, whatever the meter says
        group.average(now, left + group.real)
        spare = group.surplus - sum(self._takes(now, group, h, drawn) for h in running)
        group.short_since = (group.short_since or now) if running and spare < -BUYING_W else None
        for h in group.heaters:
            run = self._runs[h.key]
            covered = not run.running and spare >= h.power_w
            run.covered_since = (run.covered_since or now) if covered else None

    def _count_debt(self, dt: float, group: _Group, r: Readings) -> None:
        if self.level is None or self.level >= FULL_LEVEL:
            return  # a full battery hides sun that would have covered it
        would = sum(h.power_w for h in group.heaters if self._runs[h.key].running)
        more = would - group.real
        if more > 0 and self.house.sells:  # what is sold now would have gone into them first
            more = max(more - max(min(-r.grid, r.solar - r.house), 0), 0)
        self.debt = max(0.0, self.debt + more * dt / 3.6e6 / self.house.battery_kwh * 100)

    def _full(self, now: float, r: Readings) -> bool:
        """Whether the battery takes no more, so the inverter may be hiding sun."""
        if self.house.sells or r.solar < QUIET_W or r.battery < -QUIET_W or r.grid > BUYING_W:
            return False
        if self.level is not None and self.level >= FULL_LEVEL:
            return True
        limit = self.house.charge_limit_v
        at_limit = limit is not None and r.voltage is not None and r.voltage >= limit - 0.2
        return at_limit and self._quiet_since is not None and now - self._quiet_since >= FULL_S

    def _all_off(self, now: float, group: _Group, reason: str) -> None:
        for h in group.heaters:
            self._end(now, group, h, self.blocked.get(h.key, reason))

    def _end(self, now: float, group: _Group, h: Heater, reason: str) -> None:
        run = self._runs[h.key]
        if run.running:
            if now - run.since < SHORT_RUN_S:
                run.wait_until = now + run.wait
                run.wait = min(run.wait * 2, LONGEST_WAIT_S)
            else:
                run.wait = FIRST_WAIT_S
            run.running, run.tried, run.asked, run.since = False, False, False, now
            group.last_change = now
        self.decisions[h.key] = Decision(OFF, reason)

    def _stop(self, now: float, at: time, r: Readings, group: _Group, full: bool) -> None:
        for h in group.heaters:
            run = self._runs[h.key]
            if not run.running:
                continue
            if h.key in self.blocked:
                self._end(now, group, h, self.blocked[h.key])
            elif h.key in self.forced:
                run.asked = True
            elif run.asked:  # its time is over; from here the sun decides again
                self._end(now, group, h, "wait")
                run.wait_until = now
            elif not h.allowed(at):
                self._end(now, group, h, "hours")
            elif run.tried and now - run.since >= (CLIMATE_MIN_RUN_S if h.climate else TRY_S):
                run.tried = False
                if r.battery < -QUIET_W or r.grid > BUYING_W:
                    self._end(now, group, h, "sun")
        buying = group.buying_since is not None and now - group.buying_since >= BUYING_S
        low = (group.level is None or group.level <= self.keep) and not full
        if self.house.sells:  # what would be sold carries them, also under the level to keep
            low = low and group.short_since is not None and now - group.short_since >= BUYING_S
        if not buying and not low:
            return
        for h in reversed(group.heaters):  # the least important first, one at a time
            run = self._runs[h.key]
            if not run.running or h.key in self.forced:
                continue
            if self.house.sells and now - run.since < SELLING_MIN_RUN_S:
                return
            if low and not buying:
                if h.climate and now - run.since < CLIMATE_MIN_RUN_S:
                    continue
                if run.tried:
                    continue  # the inverter needs a moment to bring the hidden sun
            self._end(now, group, h, "buying" if buying else "sun" if self.house.sells else "keep")
            group.buying_since = now if buying else None
            group.short_since = None
            return

    def _start(self, now: float, at: time, r: Readings, group: _Group, full: bool, drawn: dict[str, float]) -> None:
        level = group.level
        running = [h for h in group.heaters if self._runs[h.key].running]
        # what the sun has left for heaters: what charges the battery, plus what they really take already
        sun = r.battery + group.real - max(r.grid, 0)
        left = sun - sum(self._takes(now, group, h, drawn) for h in running)
        load = r.house - group.real + sum(h.power_w for h in running)
        for h in group.heaters:
            run = self._runs[h.key]
            if run.running:
                hidden = run.tried or (full and (level is None or level <= self.keep))
                sold = self.house.sells and (level is None or level <= self.keep)
                reason = "now" if h.key in self.forced else "full" if hidden else "surplus" if sold else "spare"
                state = ON if group.controlled else TRY if hidden else RUN
                self.decisions[h.key] = Decision(state, reason)
                continue
            state, reason = self._may_start(now, at, r, level, full, h, sun, left, load)
            if state == OFF:
                self.decisions[h.key] = Decision(OFF, reason)
                continue
            if now - group.last_change < BETWEEN_CHANGES_S and reason != "now":
                self.decisions[h.key] = Decision(OFF, "wait")
                continue
            run.running, run.since = True, now
            run.tried = group.controlled and state == TRY
            run.asked = reason == "now"
            group.last_change = now
            for other in group.heaters:  # the next one waits until this one shows
                self._runs[other.key].covered_since = None
            self.decisions[h.key] = Decision(ON if group.controlled else state, reason)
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
        if h.key in self.blocked:
            return OFF, self.blocked[h.key]
        if h.key in self.forced:
            if level is None:
                return OFF, "level"  # it could go under the UPS level unseen
            return (OFF, "inverter") if load + h.power_w > INVERTER_SHARE * self.house.inverter_w else (RUN, "now")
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
        since = self._runs[h.key].covered_since
        if since is not None and now - since >= SURPLUS_S:
            return (OFF, "wait") if waiting else (RUN, "surplus")
        if full:
            return (OFF, "wait") if waiting else (TRY, "full")
        if level is None:
            return OFF, "level"
        if spare < START_SPARE_H * h.power_w:
            return OFF, "sun" if self.house.sells else "keep"
        return OFF, "next" if sun >= SUN_SHARE * h.power_w else "sun"

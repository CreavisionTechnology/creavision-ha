"""The server's plan: how full to keep the battery, hour by hour.

Plain Python without Home Assistant, so it can be tested alone.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import isfinite
from typing import Any

HOUR = timedelta(hours=1)
MOST_HOURS = 240


class BadPlan(ValueError):
    """A plan that must not be used. The text says why."""


def _time(value: Any) -> datetime:
    at = datetime.fromisoformat(value)
    if at.tzinfo is None:
        raise ValueError("a time without its zone")
    return at.astimezone(UTC)


def _numbers(values: Any, low: float, high: float) -> list[float]:
    if not isinstance(values, list) or not 1 <= len(values) <= MOST_HOURS:
        raise BadPlan("a list is missing, empty or too long")
    for v in values:
        if isinstance(v, bool) or not isinstance(v, int | float) or not isfinite(v) or not low <= v <= high:
            raise BadPlan("a value is missing or out of range")
    return [float(v) for v in values]


@dataclass
class Plan:
    """One value per hour from `start`."""

    raw: dict
    made_at: datetime
    made_for: tuple[float, float, float]
    start: datetime
    keep: list[float]
    sun: list[float]

    @classmethod
    def read(cls, raw: Any) -> Plan:
        """Check a whole plan. Raises BadPlan."""
        try:
            made_for = tuple(float(raw["made_for"][k]) for k in ("battery_kwh", "ups_pct", "cautious_pct"))
            made_at, start = _time(raw["made_at"]), _time(raw["from"])
            keep, sun = _numbers(raw["keep_pct"], -100, 100), _numbers(raw["sun_wh"], 0, 1e9)
        except (KeyError, TypeError, AttributeError, ValueError) as err:
            raise err if isinstance(err, BadPlan) else BadPlan("it cannot be read") from err
        if len(keep) != len(sun):
            raise BadPlan("its lists are not equally long")
        if start.minute or start.second or start.microsecond:
            raise BadPlan("it does not start on the hour")
        return cls(raw, made_at, made_for, start, keep, sun)

    def level(self, at: datetime) -> float | None:
        """The level to keep at a moment, on a straight line between the hours. None outside the plan."""
        hours = (at - self.start) / HOUR
        if not 0 <= hours <= len(self.keep) - 1:
            return None
        i = int(hours)
        if i == len(self.keep) - 1:
            return self.keep[i]
        return self.keep[i] + (self.keep[i + 1] - self.keep[i]) * (hours - i)


def accept(raw: Any, settings: tuple[float, float, float], old: Plan | None) -> Plan:
    """Return the plan if it may be used: complete, for these settings, and not older than the one there is."""
    plan = Plan.read(raw)
    if plan.made_for != settings:
        raise BadPlan("it was made for other settings")
    if old and plan.made_at < old.made_at:
        raise BadPlan("it is older than the one in use")
    return plan

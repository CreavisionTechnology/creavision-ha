"""Averages of a quarter of an hour, kept until the server has them.

Plain Python without Home Assistant, so it can be tested alone.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

QUARTER = timedelta(minutes=15)
KEPT = 672  # 7 days
MOST_W = 1e6  # no home reaches it: a broken sensor, and the server would refuse the whole call
LEAST_S = 600  # a value that was missing for more than 5 of the 15 minutes is left out


def start_of(at: datetime) -> datetime:
    """Return the start of the quarter that `at` is in."""
    at = at.astimezone(UTC)
    return at.replace(minute=at.minute - at.minute % 15, second=0, microsecond=0)


class Quarters:
    """Collects the steps of the running quarter and holds the finished ones, the oldest first."""

    def __init__(self, done: list[dict] | None = None) -> None:
        """Go on with the quarters that were kept."""
        self.done: list[dict] = list(done or [])[-KEPT:]
        self._start: datetime | None = None
        self._clear()

    def _clear(self) -> None:
        self._sums: dict[str, float] = {}
        self._seconds: dict[str, float] = {}
        self._hidden = 0.0
        self._on: dict[str, float] = {}
        self._energy: dict[str, float] = {}

    def add(
        self, at: datetime, seconds: float, values: dict[str, float | None], hidden: bool, drawn: dict[str, float],
        usual: dict[str, float],
    ) -> bool:  # fmt: skip
        """Count one step of the house. Returns whether it finished a quarter."""
        start = start_of(at)
        finished = self._start is not None and start != self._start and self._finish()
        self._start = start
        for name, value in values.items():
            if value is not None and abs(value) <= MOST_W:
                self._sums[name] = self._sums.get(name, 0.0) + value * seconds
                self._seconds[name] = self._seconds.get(name, 0.0) + seconds
        if hidden:
            self._hidden += seconds
        for key, watts in drawn.items():
            if 0.1 * usual[key] < watts <= MOST_W:
                self._on[key] = self._on.get(key, 0.0) + seconds
                self._energy[key] = self._energy.get(key, 0.0) + watts * seconds / 3600
        return finished

    def _finish(self) -> bool:
        """Turn the running quarter into averages."""
        averages = {k: round(self._sums[k] / s, 1) for k, s in self._seconds.items() if s >= LEAST_S}
        # a clock that was set back must not bring a quarter twice or out of order
        new = not self.done or self._start > datetime.fromisoformat(self.done[-1]["start"])
        if averages and new:
            reading: dict = {"start": self._start.isoformat(), **averages}
            if self._hidden:
                reading["sun_hidden_min"] = round(min(self._hidden / 60, 15), 1)
            if self._on:
                reading["devices"] = [
                    {"id": k, "on_min": round(min(s / 60, 15), 1), "energy_wh": round(self._energy[k], 1)}
                    for k, s in self._on.items()
                ]
            self.done = [*self.done, reading][-KEPT:]
        self._clear()
        return bool(averages) and new

    def forget(self, until: datetime) -> None:
        """Drop the quarters that ended by `until`."""
        self.done = [q for q in self.done if datetime.fromisoformat(q["start"]) + QUARTER > until]

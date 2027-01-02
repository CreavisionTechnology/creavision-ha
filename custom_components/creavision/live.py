"""The live values: once a minute, averages of the last minute, for the person's page in the account.

They go only when the person switched them on and the server asked for them. They are never sent twice: what did not get
through is given up, and the quarters of an hour of the next call still tell it.
"""

from __future__ import annotations

from collections import deque
from datetime import datetime, timedelta
import logging
from random import uniform
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

from . import client
from .const import ACCOUNT_KEY, ADDRESS, DOMAIN, LIVE, STEP_SECONDS
from .quarters import MOST_W

if TYPE_CHECKING:
    from .hub import CreavisionConfigEntry

_LOGGER = logging.getLogger(__name__)

LEAST_S = 30  # between two live calls, whatever the server says
MOST_S = 3600
TRY_AGAIN_S = (60, 120, 300, 900)
NEEDED = ("battery_pct", "sun_w", "house_w", "battery_w")
ISSUE = "live_values"


def pace(value: Any) -> int | None:
    """How often the server wants live values, in seconds. None: not at all."""
    if isinstance(value, bool) or not isinstance(value, int) or not 0 < value <= MOST_S:
        return None
    return max(value, LEAST_S)


def averages(
    steps: list[tuple[float, dict[str, float | None], dict[str, float]]], usual: dict[str, float]
) -> dict[str, Any]:
    """Turn steps of (seconds, values, power of each device) into what is sent. A value with a gap is left out."""
    total = sum(seconds for seconds, _, _ in steps)
    values = {
        name: round(sum(seconds * v[name] for seconds, v, _ in steps) / total, 1)
        for name in steps[0][1]
        if all(v[name] is not None and abs(v[name]) <= MOST_W for _, v, _ in steps)
    }
    drawn = {key: sum(seconds * min(d[key], MOST_W) for seconds, _, d in steps) / total for key in usual}
    devices = [{"id": key, "power_w": round(w, 1)} for key, w in drawn.items() if w > 0.1 * usual[key]]
    return {**values, **({"devices": devices} if devices else {})}


class Live:
    """Sends the live values while it should."""

    def __init__(self, hass: HomeAssistant, entry: CreavisionConfigEntry) -> None:
        """Start silent."""
        self.hass = hass
        self.entry = entry
        self.every: int | None = None
        self.last: datetime | None = None
        self._usual: dict[str, float] = {}
        self._steps: deque[tuple[datetime, float, dict, dict]] = deque(maxlen=MOST_S // STEP_SECONDS)
        self._failed = 0
        self._timer: CALLBACK_TYPE | None = None
        self._calling = False
        self._closed = False

    @property
    def on(self) -> bool:
        """Whether the person wants them sent."""
        return self.entry.options.get(LIVE) is True and bool(self.entry.data.get(ACCOUNT_KEY))

    @callback
    def add(self, at: datetime, seconds: float, values: dict[str, float | None], drawn: dict, usual: dict) -> None:
        """Count one step of the house. While a needed reading is missing there is nothing to send."""
        if any(values[n] is None or abs(values[n]) > MOST_W for n in NEEDED):
            self._steps.clear()
        elif self.on and self.every:
            self._usual = usual
            self._steps.append((at, seconds, values, drawn))

    @callback
    def offer(self, every: int | None) -> None:
        """Take what the server wants. A home that was connected before these values existed is asked once."""
        self.every = every
        if every and self.entry.data.get(ACCOUNT_KEY) and LIVE not in self.entry.options:
            ir.async_create_issue(
                self.hass, DOMAIN, ISSUE, is_fixable=True, severity=ir.IssueSeverity.WARNING, translation_key=ISSUE,
                data={"entry_id": self.entry.entry_id},
            )  # fmt: skip
        else:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE)
        if not every or not self.on:
            self._cancel()
        elif not self._timer and not self._calling:
            self._in(every * uniform(0.5, 1.5))  # so that not every home calls in the same second

    @callback
    def close(self) -> None:
        """Send nothing more."""
        self._closed = True
        self._cancel()

    @callback
    def _cancel(self) -> None:
        if self._timer:
            self._timer()
            self._timer = None

    @callback
    def _in(self, seconds: float) -> None:
        self._cancel()
        if not self._closed:
            self._timer = async_call_later(self.hass, max(seconds, LEAST_S), self._due)

    async def _due(self, _now: datetime) -> None:
        self._timer = None
        if self._closed or not self.every or not self.on:
            return
        self._calling, began = True, self.hass.loop.time()
        try:
            wait = await self._send()
        except Exception:
            _LOGGER.exception("The live values could not be sent")
            wait = self._again()
        finally:
            self._calling = False
        if wait is None:
            self.every = None
        elif self.every and self.on:
            self._in(wait - (self.hass.loop.time() - began))

    async def _send(self) -> float | None:
        """Send the last minute. Returns the seconds from now until the next one, or None to stop."""
        now = dt_util.utcnow()
        oldest = now - timedelta(seconds=self.every + STEP_SECONDS / 2)
        steps = [(seconds, v, d) for at, seconds, v, d in self._steps if oldest <= at <= now]
        self._steps.clear()
        data = self.entry.data
        if not steps or not client.is_ours(data[ADDRESS]):
            return self.every
        solar = averages(steps, self._usual)
        try:
            answer = await client.live(async_get_clientsession(self.hass), data[ADDRESS], data[ACCOUNT_KEY], solar)
        except client.Refused as no:
            if no.code in ("connection_ended", "too_old"):  # the next call says so to the person
                return None
            if no.code in ("bad_call", "too_large"):
                return self.every
            return no.wait or self._again()
        except client.ServerError as err:
            _LOGGER.debug("No live values (%s)", err)
            return self._again()
        self._failed, self.last = 0, dt_util.utcnow()
        if self.every:
            self.every = pace(answer.get("live_every_s"))
        return self.every

    def _again(self) -> float:
        wait = TRY_AGAIN_S[min(self._failed, len(TRY_AGAIN_S) - 1)]
        self._failed += 1
        return wait

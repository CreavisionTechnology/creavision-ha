"""The connection to the Creavision account: when to call, what to send, and the plan that comes back.

The house does not depend on it. Without an answer it goes on with the last plan, and without a plan with the cautious
level.
"""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from random import uniform
import re
from typing import TYPE_CHECKING, Any

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import client
from .const import (
    ACCOUNT_KEY,
    ADDRESS,
    BATTERY_KWH,
    CAUTIOUS_LEVEL,
    DEVICES,
    DOMAIN,
    ENDED,
    ENTITY,
    INVERTER_W,
    KEY,
    PANELS_KW,
    POWER_W,
    UPS_LEVEL,
)
from .live import Live, pace
from .plan import BadPlan, Plan, accept
from .quarters import KEPT, Quarters

if TYPE_CHECKING:
    from .hub import CreavisionConfigEntry

_LOGGER = logging.getLogger(__name__)

EVERY_S = 3 * 3600  # until the server says otherwise
TRY_AGAIN_S = (300, 900, 3600)
AFTER_CHANGE_S = 30
LEAST_S = 60  # between two calls, whatever the server says
CLOCK_OFF = timedelta(minutes=10)
REMIND = timedelta(days=7)  # before the solar plan ends
REMIND_AFTER = timedelta(days=14)


def store(hass: HomeAssistant, entry_id: str) -> Store[dict]:
    """Where the plan and the quarters not sent yet are kept."""
    return Store(hass, 1, f"{DOMAIN}.{entry_id}", private=True, atomic_writes=True)


def place(hass: HomeAssistant) -> dict[str, float] | None:
    """The place of the house, rounded to 0.05 degrees, about 5 km."""
    lat, lon = hass.config.latitude, hass.config.longitude
    if not lat and not lon:
        return None
    return {"lat": round(round(lat / 0.05) * 0.05, 2), "lon": round(round(lon / 0.05) * 0.05, 2)}


def what_is_sent(hass: HomeAssistant, options: dict) -> dict[str, Any]:
    """The settings of a call: no names, no entities, no hours."""
    where = place(hass)
    return {
        "battery_kwh": options[BATTERY_KWH],
        "ups_pct": options[UPS_LEVEL],
        "cautious_pct": options[CAUTIOUS_LEVEL],
        "inverter_w": options[INVERTER_W],
        "panels_kw": options[PANELS_KW],
        **({"place": where} if where else {}),
        "devices": [
            {"id": d[KEY], "kind": "climate" if d[ENTITY].startswith("climate.") else "plug", "power_w": d[POWER_W]}
            for d in options.get(DEVICES, [])
        ],
    }


def _stamp(value: Any) -> datetime | None:
    try:
        return dt_util.parse_datetime(value) if isinstance(value, str) else None
    except ValueError:  # in the right form, but no such day
        return None


class _Late(Exception):
    """The answer came after the connection was closed or replaced, so it says nothing about this one."""


class Link:
    """Calls the server when it is time."""

    def __init__(self, hass: HomeAssistant, entry: CreavisionConfigEntry) -> None:
        """Start with nothing kept."""
        self.hass = hass
        self.entry = entry
        self.options = dict(entry.options)
        self.settings = what_is_sent(hass, self.options)
        self.quarters = Quarters()
        self.live = Live(hass, entry)
        self.plan: Plan | None = None
        self.no_plan: str | None = None
        self.paid_until: datetime | None = None
        self._reminded: str | None = None
        self.last_call: datetime | None = None
        self.next_call: datetime | None = None
        self.not_before: datetime | None = None
        self._every = EVERY_S
        self._failed = 0
        self._most = KEPT  # quarters in one call
        self._store = store(hass, entry.entry_id)
        self._sent_settings: dict | None = None
        self._timer: CALLBACK_TYPE | None = None
        self._calling = False
        self._answered = False
        self._closed = False

    @property
    def connected(self) -> bool:
        """Whether the account allowed this home."""
        return bool(self.entry.data.get(ACCOUNT_KEY))

    @property
    def may_control(self) -> bool:
        """Whether the solar plan is paid or tried now. It also brings the history. Without internet the date counts."""
        return self.connected and self.paid_until is not None and dt_util.utcnow() < self.paid_until

    @callback
    def remind(self) -> None:
        """Say in Home Assistant that the solar plan ends soon, or has ended."""
        now, until, which = dt_util.utcnow(), self.paid_until, None
        if self.connected and until:
            if now < until <= now + REMIND:
                which = "plan_ends"
            elif until <= now < until + REMIND_AFTER:
                which = "plan_ended"
        said = f"{which} {until}" if which else ""
        if said == self._reminded:
            return
        self._reminded = said
        for key in ("plan_ends", "plan_ended"):
            if key != which:
                ir.async_delete_issue(self.hass, DOMAIN, key)
        if which:
            self._issue(which, ir.IssueSeverity.WARNING, date=dt_util.as_local(until).date().isoformat())

    @property
    def made_for(self) -> tuple[float, float, float]:
        """The settings that a plan must have been made with."""
        return tuple(float(self.settings[k]) for k in ("battery_kwh", "ups_pct", "cautious_pct"))

    async def async_load(self) -> None:
        """Take what was kept over a restart."""
        kept = await self._store.async_load() or {}
        if not self.connected and not self.entry.data.get(ENDED):
            return
        self.quarters = Quarters(kept.get("quarters"))
        self._sent_settings = kept.get("settings")
        self._every = kept.get("every", EVERY_S)
        self.last_call, self.next_call = _stamp(kept.get("last_call")), _stamp(kept.get("next_call"))
        self.not_before = _stamp(kept.get("not_before"))
        self.paid_until = _stamp(kept.get("paid_until"))
        self.live.every = pace(kept.get("live_every"))
        if kept.get("plan"):
            try:
                self.plan = accept(kept["plan"], self.made_for, None)
            except BadPlan as err:
                _LOGGER.debug("The kept plan is not used: %s", err)

    @callback
    def async_start(self) -> CALLBACK_TYPE:
        """Plan the first call."""
        self.live.offer(self.live.every if self.connected else None)
        if self.connected:
            self._plan_first()
        elif self.entry.data.get(ENDED):
            self.entry.async_start_reauth(self.hass)
        return self._stop

    @callback
    def _stop(self) -> None:
        self._closed = True
        self.live.close()
        if self._timer:
            self._timer()
            self._timer = None

    @callback
    def _plan_first(self) -> None:
        now = dt_util.utcnow()
        if self.last_call is None or self._sent_settings != self.settings:
            wait = AFTER_CHANGE_S if self.last_call else 1
        else:
            wait = (self.next_call - now).total_seconds() if self.next_call else 0
            if wait <= 0:  # after a power cut not every home calls in the same second
                wait = uniform(5, 120)
        if self.not_before:
            wait = max(wait, (self.not_before - now).total_seconds())
        self._in(min(wait, 86400))

    @callback
    def _in(self, seconds: float) -> None:
        if self._timer:
            self._timer()
        self.next_call = dt_util.utcnow() + timedelta(seconds=seconds)
        self._timer = None if self._closed else async_call_later(self.hass, seconds, self._due)

    @callback
    def add(self, at: datetime, seconds: float, values: dict, hidden: bool, drawn: dict, usual: dict) -> None:
        """Count one step of the house."""
        if not self.connected:
            return
        self.live.add(at, seconds, values, drawn, usual)
        if self.quarters.add(at, seconds, values, hidden, drawn, usual):
            self._keep()

    @callback
    def _keep(self) -> None:
        if not self._closed:
            self._store.async_delay_save(self._kept, 10)

    def _kept(self) -> dict:
        def text(at: datetime | None) -> str | None:
            return at.isoformat() if at else None

        return {
            "quarters": self.quarters.done,
            "settings": self._sent_settings,
            "plan": self.plan.raw if self.plan else None,
            "every": self._every,
            "live_every": self.live.every,
            "last_call": text(self.last_call),
            "next_call": text(self.next_call),
            "not_before": text(self.not_before),
            "paid_until": text(self.paid_until),
        }

    async def async_close(self) -> None:
        """Stop, and keep everything now: the next start reads it at once."""
        self._stop()
        if self.connected or self.entry.data.get(ENDED):
            await self._store.async_save(self._kept())
        else:
            await self._store.async_remove()

    async def async_update_now(self) -> None:
        """Call because the person asks for it."""
        now = dt_util.utcnow()
        least = self.last_call + timedelta(seconds=LEAST_S) if self.last_call else now
        until = max(least, self.not_before or least)
        if not self.connected:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="not_connected")
        if until > now:
            minutes = str(max(1, round((until - now).total_seconds() / 60 + 0.5)))
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="wait", translation_placeholders={"minutes": minutes}
            )
        self._answered = False
        await self._due(now)
        if not self.connected:  # the account ended it with this call
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="not_connected")
        if not self._answered:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="no_answer")

    async def _due(self, _now: datetime) -> None:
        if self._calling or self._closed or not self.connected:
            return
        self._calling = True
        if self._timer:
            self._timer()
            self._timer = None
        try:
            wait = await self._call()
        except _Late:
            return
        except Exception:
            _LOGGER.exception("A call to the account failed")
            wait = self._again("an error here")
        finally:
            self._calling = False
        if wait is None:
            self.next_call = None
        else:
            self._in(wait)
        self._keep()

    async def _call(self) -> float | None:
        """Make one call. Returns the seconds until the next one, or None to stop."""
        data = self.entry.data
        sent = self.quarters.done[: self._most]
        part = {"version": 1, "settings": self.settings, "readings": sent}
        session = async_get_clientsession(self.hass)
        now, key = dt_util.utcnow(), data[ACCOUNT_KEY]
        answer, failed = {}, None
        try:
            if not client.is_ours(data[ADDRESS]):
                raise client.ServerError("the address is not Creavision's")
            answer = await client.call(session, data[ADDRESS], key, now.isoformat(), {"solar": part})
        except client.ServerError as err:
            failed = err
        if self._closed or self.entry.data.get(ACCOUNT_KEY) != key:
            raise _Late
        if isinstance(failed, client.Refused):
            return self._refused(failed, sent)
        if failed:
            return self._again(str(failed))
        self._failed, self.not_before, self.last_call = 0, None, dt_util.utcnow()
        self._sent_settings, self._answered = self.settings, True
        self.live.offer(pace(answer.get("live_every_s")))
        self._take(answer, sent)
        return self._pace(answer, len(sent))

    def _pace(self, answer: dict, sent: int) -> float:
        wait = answer.get("next_call_s")
        if isinstance(wait, bool) or not isinstance(wait, int) or not 0 <= wait <= 86400:
            wait = EVERY_S
        self._every = max(wait, LEAST_S)
        if sent == self._most and self.quarters.done:  # there is more than fits in one call
            return min(self._every, TRY_AGAIN_S[0])
        return self._every

    def _refused(self, no: client.Refused, sent: list[dict]) -> float | None:
        if no.code == "connection_ended":
            _LOGGER.warning("The account ended the connection. The dashboard and the rules go on without it")
            data = {k: v for k, v in self.entry.data.items() if k != ACCOUNT_KEY}
            self.hass.config_entries.async_update_entry(self.entry, data={**data, ENDED: True})
            self.last_call = None  # a new connection calls at once
            self.live.offer(None)
            self.entry.async_start_reauth(self.hass)
            return None
        if no.code == "too_old":
            self._issue("too_old", ir.IssueSeverity.ERROR)
            return None
        if no.code == "too_large" and len(sent) > 1:
            self._most = len(sent) // 2
            return LEAST_S
        if no.code == "bad_call":
            # The same call would be refused for ever, so what was in it is given up.
            _LOGGER.warning("The server could not read a call. %d quarters of an hour are not sent", len(sent))
            self._drop(sent)
            return self._every
        if no.wait:
            self._failed += 1
            self.not_before = dt_util.utcnow() + timedelta(seconds=no.wait)
            return no.wait
        return self._again(str(no))

    def _again(self, why: str) -> float:
        wait = TRY_AGAIN_S[self._failed] if self._failed < len(TRY_AGAIN_S) else self._every
        self._failed += 1
        _LOGGER.debug("No call (%s). The next one is in %d s", why, wait)
        return wait

    def _drop(self, sent: list[dict]) -> None:
        gone = {q["start"] for q in sent}
        self.quarters.done = [q for q in self.quarters.done if q["start"] not in gone]

    def _issue(self, key: str, severity: ir.IssueSeverity, **words: str) -> None:
        ir.async_create_issue(
            self.hass, DOMAIN, key, is_fixable=False, severity=severity, translation_key=key,
            translation_placeholders=words or None,
        )  # fmt: skip

    def _take(self, answer: dict, sent: list[dict]) -> None:
        """Use what came back."""
        ir.async_delete_issue(self.hass, DOMAIN, "too_old")
        update = answer.get("update_to")
        if isinstance(update, str) and re.fullmatch(r"\d+(\.\d+){1,3}", update):
            self._issue("update", ir.IssueSeverity.WARNING, version=update)
        else:
            ir.async_delete_issue(self.hass, DOMAIN, "update")

        server_time = _stamp(answer.get("time"))
        if server_time and server_time.tzinfo and abs(server_time - dt_util.utcnow()) > CLOCK_OFF:
            self._issue("clock", ir.IssueSeverity.WARNING)
        else:
            ir.async_delete_issue(self.hass, DOMAIN, "clock")

        address = answer.get("address")
        if isinstance(address, str) and address != self.entry.data[ADDRESS] and client.is_ours(address):
            self.hass.config_entries.async_update_entry(self.entry, data={**self.entry.data, ADDRESS: address})

        parts = answer.get("parts")
        solar = parts.get("solar") if isinstance(parts, dict) else None
        if not isinstance(solar, dict):
            self.no_plan = "not_ready"
            return
        if problem := solar.get("problem"):
            _LOGGER.warning("The server did not take the readings: %s", str(problem)[:40])
            self.no_plan = "not_ready"
            if problem == "bad_part":
                self._drop(sent)
            return
        self._take_paid(solar.get("paid_until"))
        until = _stamp(solar.get("stored_until"))
        if until and until.tzinfo:
            self.quarters.forget(until)
        if solar.get("plan") is None:
            self.no_plan = str(solar.get("no_plan"))[:40]
            return
        try:
            self.plan, self.no_plan = accept(solar["plan"], self.made_for, self.plan), None
        except BadPlan as err:
            _LOGGER.warning("The new plan is not used: %s", err)

    def _take_paid(self, given: Any) -> None:
        """Until when the home may control. Without the field it may not, and an earlier date is kept to say so."""
        now, until = dt_util.utcnow(), _stamp(given)
        if until and until.tzinfo:
            self.paid_until = until
        elif self.paid_until and self.paid_until > now:
            self.paid_until = now


async def async_end(hass: HomeAssistant, data: dict[str, Any]) -> bool:
    """Tell the server that this home ends its connection. Returns whether the server knows."""
    if not data.get(ACCOUNT_KEY) or not client.is_ours(data[ADDRESS]):
        return True
    try:
        await client.end(async_get_clientsession(hass), data[ADDRESS], data[ACCOUNT_KEY])
    except client.Refused as no:
        return no.code == "connection_ended"
    except client.ServerError:
        return False
    return True

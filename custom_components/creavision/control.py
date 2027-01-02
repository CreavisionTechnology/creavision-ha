"""Switches the devices that the person lets it control, and puts them back.

The rules say what should run. This file brings the devices there, one look every 10 seconds, and keeps three promises:
what a person changes by hand is left alone until the next day, what was switched on here is switched off again when
Home Assistant stops, and after a crash everything is put right at the next start. For that, what it switched on is
written down before it is switched on. An order counts as done only once the device is seen to have followed it.
"""

from __future__ import annotations

from asyncio import Lock, gather, timeout
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import partial
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.const import (
    ATTR_ENTITY_ID,
    ATTR_TEMPERATURE,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import CLIMATE_MODE, DOMAIN, ENTITY, KEY, NAME, OTHER, STAYS_ON, TARGET, TIMER_BUTTON

if TYPE_CHECKING:
    from .hub import Hub

_LOGGER = logging.getLogger(__name__)

RUN_NOW = timedelta(hours=1)
AGAIN_S = 60  # an order that changed nothing is given again after this long
TRIES = 3  # after so many the device counts as silent
SETTLE_S = 30  # a climate device may show what was ordered and take it back, or correct its numbers, this long
TAKEN_BACK_S = 90  # a plug that says on again this long after it went off missed the order: many are asked every 30 s
SILENT_S = 120  # a device may be away this long before its run ends
PRESS_S = 120  # how often the off timer of a plug starts again
TIMER_S = 270  # a plug with a timer that goes off after this long without a press did it by itself
ORDER_S = 15  # the longest wait for one order

HAND = "hand"
STOPPED = "stopped"
SILENT = "silent"

type Look = tuple[str, float | None]  # on or off, or the mode, with the target of a climate device


def store(hass: HomeAssistant, entry_id: str) -> Store[dict]:
    """Where it is written down what is controlled and what was switched on."""
    return Store(hass, 1, f"{DOMAIN}.{entry_id}.control", private=True, atomic_writes=True)


def timer_button(hass: HomeAssistant, entity: str) -> str | None:
    """The button that starts a plug's off timer, for plugs that have one."""
    registry = er.async_get(hass)
    plug = registry.async_get(entity)
    if plug is None or plug.device_id is None or plug.domain != "switch":
        return None
    for other in er.async_entries_for_device(registry, plug.device_id):
        if other.domain == "button" and (other.original_name or "").casefold() == TIMER_BUTTON:
            return other.entity_id
    return None


def _number(value: Any) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None


@dataclass
class Device:
    """What is known about one device. The first part is kept over a restart."""

    entity: str
    may: bool = False  # the person lets it be controlled
    taken: bool = False  # it is controlled now
    was_on: bool = False  # as a plug was before that
    on: bool = False  # switched on here, and not yet put back
    before: list | None = None  # the mode and the target of a climate device before that
    back: bool = False  # it is being given back as it was
    pause: str | None = None
    pause_day: str | None = None
    run_until: str | None = None

    settings: dict = field(default_factory=dict)
    want: bool | None = None  # the last order
    ordered: float = 0
    reached: bool = True
    tries: int = 0
    seen: Look | None = None
    other_look: bool = False
    away_since: float | None = float("-inf")
    pressed: float = float("-inf")

    KEPT = ("entity", "may", "taken", "was_on", "on", "before", "back", "pause", "pause_day", "run_until")

    @property
    def climate(self) -> bool:
        """A climate device, else a plug."""
        return self.entity.startswith("climate.")

    def kept(self) -> dict:
        """What is written down."""
        return {k: getattr(self, k) for k in self.KEPT}


def look(hass: HomeAssistant, entity: str) -> Look | None:
    """How the device is now, or None when it does not say."""
    state = hass.states.get(entity)
    if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
        return None
    if entity.startswith("climate."):
        return state.state, _number(state.attributes.get(ATTR_TEMPERATURE))
    return state.state, None


async def order(hass: HomeAssistant, domain: str, service: str, entity: str, **data: Any) -> None:
    """Give one order and wait until it was taken."""
    async with timeout(ORDER_S):
        await hass.services.async_call(domain, service, {ATTR_ENTITY_ID: entity, **data}, blocking=True)


async def put_back(hass: HomeAssistant, device: Device) -> None:
    """Switch off what was switched on here. A climate device gets its old target and mode."""
    if not device.climate:
        await order(hass, "switch", SERVICE_TURN_OFF, device.entity)
        return
    mode, target = device.before or [STATE_OFF, None]
    try:
        if target is not None:
            await order(hass, "climate", "set_temperature", device.entity, **{ATTR_TEMPERATURE: target})
    finally:  # off matters more than the old target
        now = look(hass, device.entity)
        if now is None or now[0] != mode:
            await order(hass, "climate", "set_hvac_mode", device.entity, hvac_mode=mode)


async def give_back(hass: HomeAssistant, device: Device) -> None:
    """Leave the device as it was before it was controlled. Only for the removal, where nothing can try again."""
    if device.climate:
        if device.on:
            await put_back(hass, device)
    elif device.taken and device.was_on and device.pause != HAND:
        await order(hass, "switch", SERVICE_TURN_ON, device.entity)
    elif device.on:
        await put_back(hass, device)
    device.on = device.taken = False


@dataclass
class Control:
    """All devices of the home."""

    hub: Hub
    devices: dict[str, Device] = field(default_factory=dict)
    leaving: list[Device] = field(default_factory=list)  # no longer picked, still to be given back
    _closed: bool = False

    def __post_init__(self) -> None:
        """Start with nothing controlled."""
        self.hass = self.hub.hass
        self.settings = {d[KEY]: d for d in self.hub.devices}
        self.devices = {key: Device(d[ENTITY], settings=d) for key, d in self.settings.items()}
        self._store = store(self.hass, self.hub.entry.entry_id)
        self._lock = Lock()

    async def async_load(self) -> None:
        """Take what was written down. What is still on from before a crash is put right by the first looks."""
        for key, kept in (await self._store.async_load() or {}).get("devices", {}).items():
            device = Device(**{k: v for k, v in kept.items() if k in Device.KEPT})
            if key in self.devices and self.devices[key].entity == device.entity:
                device.settings = self.settings[key]
                self.devices[key] = device
            elif device.on or (device.taken and device.was_on):
                device.back = True
                self.leaving.append(device)

    def _kept(self) -> dict:
        left = {f"left_{i}": d.kept() for i, d in enumerate(self.leaving)}
        return {"devices": {**{k: d.kept() for k, d in self.devices.items()}, **left}}

    # ---- what the person does

    def active(self, key: str) -> bool:
        """Whether this device may be switched now."""
        return self.hub.link.may_control and self.devices[key].may and self.safe(key) and self._other(key) is False

    def safe(self, key: str) -> bool:
        """Whether the person knows what happens at a crash, where there is something to know."""
        device = self.devices[key]
        return bool(device.climate or self.settings[key].get(STAYS_ON) or timer_button(self.hass, device.entity))

    def _other(self, key: str) -> bool | None:
        """Whether another automation controls it. None while its switch does not answer, which counts as on."""
        other = self.settings[key].get(OTHER)
        if not other:
            return False
        state = self.hass.states.get(other)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None
        return state.state != STATE_OFF

    def problem(self, key: str) -> str | None:
        """Why it can not be controlled, as the key of a text."""
        if not self.hub.link.may_control:
            return "no_control"
        if not self.safe(key):
            return "stays_on"
        return None if self._other(key) is False else "other_controls"

    async def async_allow(self, key: str) -> None:
        """Take a device over."""
        if problem := self.problem(key):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key=problem,
                translation_placeholders={"device": self.settings[key][NAME]},
            )  # fmt: skip
        device = self.devices[key]
        device.may, device.pause, device.back, device.want = True, None, False, None
        await self._now()

    async def async_forbid(self, key: str) -> None:
        """Give a device back as it was."""
        device = self.devices[key]
        async with self._lock:
            by_hand = device.pause == HAND
            device.may, device.pause, device.run_until, device.want = False, None, None, None
            device.taken = device.taken and not by_hand  # what the person did by hand stays
            device.back = device.taken or device.on
        await self._now()

    async def async_run(self, key: str) -> None:
        """Run for an hour, whatever the sun does. Never under the UPS level."""
        if problem := self.problem(key) or (None if self.devices[key].may else "not_allowed"):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key=problem,
                translation_placeholders={"device": self.settings[key][NAME]},
            )  # fmt: skip
        device = self.devices[key]
        device.pause = device.want = None
        device.run_until = (dt_util.utcnow() + RUN_NOW).isoformat()
        await self._now()

    async def async_stop(self, key: str) -> None:
        """Stay off until tomorrow."""
        device = self.devices[key]
        self._pause(device, STOPPED)
        device.want = None
        await self._now()

    async def async_resume(self, key: str) -> None:
        """Follow the sun again."""
        device = self.devices[key]
        device.pause = device.run_until = device.want = None
        await self._now()

    @callback
    def _pause(self, device: Device, why: str) -> None:
        device.pause, device.pause_day, device.run_until = why, dt_util.now().date().isoformat(), None

    async def _now(self) -> None:
        await self._store.async_save(self._kept())
        self.hub.step_now()

    # ---- before and after the rules

    @callback
    def prepare(self, now: float) -> None:
        """Look at the devices and tell the rules which are controlled, which must stay off and which must run."""
        watcher, changed = self.hub.watcher, False
        today = dt_util.now().date().isoformat()
        watcher.controlled, watcher.blocked, watcher.forced = set(), {}, set()
        for key, device in self.devices.items():
            if device.pause and device.pause_day != today:
                device.pause, changed = None, True
            if device.run_until and datetime.fromisoformat(device.run_until) <= dt_util.utcnow():
                device.run_until, changed = None, True
            changed |= self._look(now, device)
            if device.back:
                continue
            if not self.active(key):
                if (
                    device.taken and self._other(key) is not None
                ):  # the plan ended, or another automation took over: back to advice
                    device.taken, device.run_until, changed = False, None, True
                continue
            if not device.taken and device.seen is not None:
                device.taken, device.was_on, changed = True, device.seen[0] == STATE_ON, True
                device.want = None
            watcher.controlled.add(key)
            if device.pause:
                watcher.blocked[key] = device.pause
            elif device.away_since is not None and now - device.away_since >= SILENT_S:
                watcher.blocked[key] = SILENT
            elif device.run_until:
                watcher.forced.add(key)
        for device in self.leaving:
            changed |= self._look(now, device)
        self.leaving = [d for d in self.leaving if d.back or d.on or now - d.ordered < TAKEN_BACK_S]
        if changed:
            self._keep()

    @callback
    def _look(self, now: float, device: Device) -> bool:
        """See what the device does. Returns whether a person changed it."""
        seen = look(self.hass, device.entity)
        if seen is None:
            if device.away_since is None:
                device.away_since = now
            device.seen, device.other_look = None, False
            return False
        if device.away_since is not None:  # back again, perhaps in another state: that was nobody's hand
            device.away_since = device.want = device.seen = None
            device.reached = True
        if not device.reached:
            return self._followed(now, device, seen)
        if device.climate and now - device.ordered < SETTLE_S:
            return False
        ours = device.climate and device.on and device.want
        if seen == device.seen or (device.seen is None and not (ours and not self._is(device, seen, True))):
            device.seen, device.other_look = seen, False
            return False
        if not device.other_look:  # once more, a state can flicker
            device.other_look = True
            return False
        device.seen, device.other_look = seen, False
        if not device.climate and device.want is False and seen[0] == STATE_ON and now - device.ordered < TAKEN_BACK_S:
            device.on, device.want = True, None  # it showed off too early: the order got lost
            return True
        if not device.taken or not device.may:
            return False
        by_timer = device.on and seen[0] == STATE_OFF and now - device.pressed >= TIMER_S
        if by_timer and timer_button(self.hass, device.entity):
            device.want = None
            return False
        device.on, device.before, device.want = False, None, None
        self._pause(device, HAND)
        return True

    def _followed(self, now: float, device: Device, seen: Look) -> bool:
        """Take note if the device did as ordered. A climate device is believed only when it has settled."""
        if device.climate and not device.want and now - device.ordered < SETTLE_S:
            return False
        if not self._is(device, seen, device.want) and not self._rounded(device, seen):
            return False
        device.reached, device.other_look = True, False
        device.seen = None if device.climate else seen
        self._done(device)
        return True

    def _done(self, device: Device) -> None:
        """The device was seen to follow."""
        if device.back:
            device.back = device.taken = False
        elif device.want:
            return
        device.on, device.before = False, None

    def _rounded(self, device: Device, seen: Look) -> bool:
        """Whether a climate device took its old target in its own way. That is no reason to go on for ever."""
        if not device.climate or device.want or not device.before or not device.settings:
            return False
        raised = self._goal(device)[1]
        return seen[0] == device.before[0] and seen[1] is not None and abs(seen[1] - raised) > 1

    def _is(self, device: Device, seen: Look, want: bool | None) -> bool:
        """Whether the device is as ordered."""
        if not device.climate:
            return (seen[0] == STATE_ON) == bool(want)
        mode, target = self._goal(device) if want else device.before or [STATE_OFF, None]
        near = mode == STATE_OFF or None in (target, seen[1]) or abs(target - seen[1]) <= 1
        return seen[0] == mode and near

    def _goal(self, device: Device) -> tuple[str, float]:
        """The mode and the target while there is sun to spare. A higher target of the person's own stays."""
        mode, target = device.settings[CLIMATE_MODE], device.settings[TARGET]
        if device.before and device.before[0] == mode and device.before[1] is not None:
            target = max(target, device.before[1]) if mode == "heat" else min(target, device.before[1])
        return mode, target

    @callback
    def follow(self, now: float) -> None:
        """Bring the devices where the rules want them."""
        if self._closed or self._lock.locked():
            return
        watcher, jobs = self.hub.watcher, []
        for key, device in [*self.devices.items(), *((None, d) for d in self.leaving)]:
            if device.run_until and key and watcher.decisions[key].reason == "ups":
                device.run_until = None
            seen = look(self.hass, device.entity)
            if seen is None:
                continue
            if device.back:
                want = not device.climate and device.taken and device.was_on
            elif key in watcher.controlled and device.taken and device.pause != HAND:
                want = watcher.running(key)
            elif device.on:
                want = False
            else:
                continue
            if device.want is not want:
                if want:
                    done = device.on and self._is(device, seen, True)
                elif device.on:  # from before a stop. Without an order since the start, what it shows is the truth
                    done = not device.ordered and (self._is(device, seen, False) or self._rounded(device, seen))
                else:  # a climate device that was not raised here is the person's own while there is no sun
                    done = device.climate or self._is(device, seen, False)
                if done:
                    device.want, device.reached = want, True
                    if device.on or device.back:
                        self._done(device)
                        self._keep()
                else:
                    device.tries = 0
                    jobs.append((device, want))
            elif not device.reached and now - device.ordered >= AGAIN_S:
                if want and device.tries >= TRIES and not device.back:
                    _LOGGER.warning("%s does not follow. It is left off until tomorrow or until resumed", device.entity)
                    self._pause(device, SILENT)
                    self._keep()
                else:
                    jobs.append((device, want))
            elif (
                want
                and not device.climate
                and not device.back
                and now - device.pressed >= PRESS_S
                and timer_button(self.hass, device.entity)
            ):
                jobs.append((device, want))
        if jobs:
            jobs.sort(key=lambda job: job[1])  # off comes first
            self.hass.async_create_task(self._do(now, jobs), "creavision control")

    async def _do(self, now: float, jobs: list[tuple[Device, bool]]) -> None:
        async with self._lock:
            if self._closed:
                return
            for device, want in jobs:
                if want and not device.on:
                    seen = look(self.hass, device.entity)
                    device.before = list(seen) if device.climate and seen else None
                    device.on = True
                again = want and device.want and device.reached  # only the timer of the plug starts again
                device.want = want
                if not again:
                    device.ordered, device.reached, device.tries = now, False, device.tries + 1
            await self._store.async_save(self._kept())  # before anything is switched on
            for device, want in jobs:
                if self._closed:
                    return
                if await self._try(self._switch_on if want else partial(put_back, self.hass), device):
                    device.pressed = now
                    if (
                        not device.reached
                        and (seen := look(self.hass, device.entity))
                        and self._followed(now, device, seen)
                    ):
                        self._keep()

    async def _try(self, what: Callable[[Device], Coroutine[Any, Any, None]], device: Device) -> bool:
        try:
            await what(device)
        except Exception as err:  # whatever the other integration raises, the next device gets its turn
            _LOGGER.debug("%s did not take an order: %s", device.entity, err)
            return False
        return True

    async def _switch_on(self, device: Device) -> None:
        if not device.climate:
            button = None if device.back else timer_button(self.hass, device.entity)
            if button:
                await order(self.hass, "button", "press", button)
            else:
                await order(self.hass, "switch", SERVICE_TURN_ON, device.entity)
            return
        mode, target = self._goal(device)
        seen = look(self.hass, device.entity)
        if seen is None or seen[0] != mode:
            await order(self.hass, "climate", "set_hvac_mode", device.entity, hvac_mode=mode)
        await order(self.hass, "climate", "set_temperature", device.entity, **{ATTR_TEMPERATURE: target})

    @callback
    def _keep(self) -> None:
        if not self._closed:
            self._store.async_delay_save(self._kept, 1)

    async def async_close(self) -> None:
        """Switch off what was switched on here, before Home Assistant stops or the integration is unloaded.

        Whether the devices follow is not waited for. They stay written down, and the next start looks at them.
        """
        if self._closed:
            return
        self._closed = True
        async with self._lock:
            # one that is being given back switched on goes on with that at the next start
            on = [d for d in self.devices.values() if d.on and not (d.back and d.was_on and not d.climate)]
            await gather(*(self._try(partial(put_back, self.hass), d) for d in on))
            await self._store.async_save(self._kept())


async def async_leave(hass: HomeAssistant, entry_id: str) -> None:
    """The integration is removed: give everything back as it was, and forget it."""
    kept = store(hass, entry_id)
    for one in (await kept.async_load() or {}).get("devices", {}).values():
        device = Device(**{k: v for k, v in one.items() if k in Device.KEPT})
        try:
            await give_back(hass, device)
        except Exception as err:
            _LOGGER.warning("A device could not be given back as it was: %s", err)
    await kept.async_remove()

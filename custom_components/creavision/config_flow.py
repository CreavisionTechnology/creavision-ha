"""Set-up: pick the readings, check them, describe the house, pick the devices."""

from __future__ import annotations

from asyncio import Task, sleep
from collections.abc import Mapping
import logging
import re
import time as clock
from typing import Any
from uuid import uuid4

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlowWithReload,
)
from homeassistant.const import PERCENTAGE, UnitOfElectricPotential, UnitOfEnergy, UnitOfPower, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import selector as sel
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import voluptuous as vol

from . import client
from .const import (
    ACCOUNT_KEY,
    ADDRESS,
    BATTERY_FIRST,
    BATTERY_INVERTED,
    BATTERY_KWH,
    BATTERY_LEVEL,
    BATTERY_POWER,
    BATTERY_VOLTAGE,
    CAUTIOUS_LEVEL,
    CHARGE_CURRENT,
    CHARGE_LIMIT,
    CLIMATE_MODE,
    DEVICES,
    DISCHARGE_CURRENT,
    DOMAIN,
    ENDED,
    ENTITY,
    GRID_INVERTED,
    GRID_POWER,
    HEATERS_FIRST,
    HOURS_FROM,
    HOURS_TO,
    HOUSE_POWER,
    INVERTER_W,
    KEY,
    LIVE,
    MAX_DEVICES,
    NAME,
    NOT_SOLD,
    OTHER,
    PANELS_KW,
    POWER_ENTITY,
    POWER_W,
    SERVER,
    SOLAR_POWER,
    STAYS_ON,
    SURPLUS,
    TARGET,
    UPS_LEVEL,
)
from .control import timer_button
from .hub import read
from .link import async_end
from .rules import ABOVE_UPS
from .words import describe

_LOGGER = logging.getLogger(__name__)

READINGS = {
    BATTERY_LEVEL: ("battery", True),
    SOLAR_POWER: ("power", True),
    HOUSE_POWER: ("power", True),
    BATTERY_POWER: ("power", False),
    CHARGE_CURRENT: ("current", False),
    DISCHARGE_CURRENT: ("current", False),
    BATTERY_VOLTAGE: ("voltage", False),
    GRID_POWER: ("power", False),
}


def _sensor(device_class: str) -> sel.EntitySelector:
    if device_class == "battery":  # some battery monitors do not say what their percent is
        return sel.EntitySelector(sel.EntitySelectorConfig(domain=["sensor", "input_number"]))
    kinds = [{"domain": "sensor", "device_class": device_class}, {"domain": "input_number"}]
    return sel.EntitySelector(sel.EntitySelectorConfig(filter=kinds))


def _number(low: float, high: float, step: float, unit: str) -> sel.NumberSelector:
    return sel.NumberSelector(
        sel.NumberSelectorConfig(min=low, max=high, step=step, unit_of_measurement=unit, mode="box")
    )


READINGS_SCHEMA = vol.Schema(
    {
        **{
            (vol.Required if needed else vol.Optional)(name): _sensor(device_class)
            for name, (device_class, needed) in READINGS.items()
        },
        vol.Optional(CHARGE_LIMIT): _number(10, 1000, 0.1, UnitOfElectricPotential.VOLT),
    }
)
HOUSE_SCHEMA = vol.Schema(
    {
        vol.Required(BATTERY_KWH): _number(0.5, 200, 0.1, UnitOfEnergy.KILO_WATT_HOUR),
        vol.Required(UPS_LEVEL, default=30): _number(0, 90, 1, PERCENTAGE),
        vol.Required(CAUTIOUS_LEVEL, default=80): _number(5, 100, 1, PERCENTAGE),
        vol.Required(INVERTER_W): _number(300, 100000, 100, UnitOfPower.WATT),
        vol.Required(PANELS_KW): _number(0.1, 200, 0.1, UnitOfPower.KILO_WATT),
        vol.Required(SURPLUS, default=NOT_SOLD): sel.SelectSelector(
            sel.SelectSelectorConfig(options=[NOT_SOLD, BATTERY_FIRST, HEATERS_FIRST], translation_key="surplus")
        ),
    }
)


def _live(now: bool) -> vol.Required:
    return vol.Required(LIVE, default=now)


class Steps:
    """The steps that set-up and changing the settings share. `self.settings` collects the answers."""

    settings: dict[str, Any]
    _chosen: list[str]
    _done: list[dict[str, Any]]

    async def _after_readings(self) -> ConfigFlowResult:
        raise NotImplementedError

    async def _after_house(self) -> ConfigFlowResult:
        raise NotImplementedError

    async def _finish(self) -> ConfigFlowResult:
        raise NotImplementedError

    async def async_step_readings(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick the entities to read."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(BATTERY_POWER) and not (
                user_input.get(CHARGE_CURRENT) and user_input.get(BATTERY_VOLTAGE)
            ):
                errors["base"] = "battery_power_missing"
            else:
                for name in (*READINGS, CHARGE_LIMIT):
                    self.settings.pop(name, None)
                self.settings.update(user_input)
                return await self.async_step_check()
        return self.async_show_form(
            step_id="readings",
            data_schema=self.add_suggested_values_to_schema(READINGS_SCHEMA, user_input or self.settings),
            errors=errors,
        )

    async def async_step_check(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Say in words what is read, and let one switch turn a wrong sign."""
        flags = [BATTERY_INVERTED] + ([GRID_INVERTED] if self.settings.get(GRID_POWER) else [])
        if user_input is not None:
            turned = any(bool(user_input.get(f)) != bool(self.settings.get(f)) for f in flags)
            self.settings.update({f: bool(user_input.get(f)) for f in flags})
            if not turned:
                return await self._after_readings()
        readings, _ = read(self.hass, self.settings)
        return self.async_show_form(
            step_id="check",
            data_schema=vol.Schema(
                {vol.Required(f, default=bool(self.settings.get(f))): sel.BooleanSelector() for f in flags}
            ),
            description_placeholders={"now": describe(readings, self.hass.config.language)},
        )

    async def async_step_house(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Describe the house."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CAUTIOUS_LEVEL] < user_input[UPS_LEVEL] + ABOVE_UPS:
                errors[CAUTIOUS_LEVEL] = "cautious_too_low"
            elif user_input[SURPLUS] != NOT_SOLD and not self.settings.get(GRID_POWER):
                errors[SURPLUS] = "grid_needed"
            else:
                self.settings.update(user_input)
                return await self._after_house()
        return self.async_show_form(
            step_id="house",
            data_schema=self.add_suggested_values_to_schema(HOUSE_SCHEMA, user_input or self.settings),
            errors=errors,
        )

    async def async_step_devices(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Pick up to four devices, the most important first."""
        errors: dict[str, str] = {}
        if user_input is not None:
            chosen = list(dict.fromkeys(user_input.get(DEVICES, [])))
            if len(chosen) > MAX_DEVICES:
                errors[DEVICES] = "too_many_devices"
            else:
                self._chosen, self._done = chosen, []
                return await self._next_device()
        before = [d[ENTITY] for d in self.settings.get(DEVICES, [])]
        schema = vol.Schema(
            {
                vol.Optional(DEVICES): sel.EntitySelector(
                    sel.EntitySelectorConfig(domain=["switch", "climate"], multiple=True, reorder=True)
                )
            }
        )
        return self.async_show_form(
            step_id="devices",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {DEVICES: before}),
            errors=errors,
        )

    async def _next_device(self) -> ConfigFlowResult:
        if len(self._done) < len(self._chosen):
            return await self.async_step_device()
        self.settings[DEVICES] = self._done
        return await self._finish()

    async def async_step_device(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Describe one device."""
        entity = self._chosen[len(self._done)]
        climate = entity.startswith("climate.")
        old = next((d for d in self.settings.get(DEVICES, []) if d[ENTITY] == entity), {})
        state = self.hass.states.get(entity)
        name = state.name if state else entity
        errors: dict[str, str] = {}
        if user_input is not None:
            if bool(user_input.get(HOURS_FROM)) != bool(user_input.get(HOURS_TO)):
                errors["base"] = "hours_incomplete"
            else:
                self._done.append({KEY: old.get(KEY) or uuid4().hex[:8], ENTITY: entity, **user_input})
                return await self._next_device()
        fields: dict[Any, Any] = {
            vol.Required(NAME, default=name): sel.TextSelector(),
            vol.Required(POWER_W): _number(10, 20000, 10, UnitOfPower.WATT),
            vol.Optional(POWER_ENTITY): _sensor("power"),
            vol.Optional(HOURS_FROM): sel.TimeSelector(),
            vol.Optional(HOURS_TO): sel.TimeSelector(),
        }
        if climate:
            fields[vol.Required(CLIMATE_MODE, default="heat")] = sel.SelectSelector(
                sel.SelectSelectorConfig(options=["heat", "cool"], translation_key="climate_mode")
            )
            fields[vol.Required(TARGET)] = _number(5, 35, 0.5, UnitOfTemperature.CELSIUS)
        elif not timer_button(self.hass, entity):
            fields[vol.Optional(STAYS_ON, default=False)] = sel.BooleanSelector()
        fields[vol.Optional(OTHER)] = sel.EntitySelector(
            sel.EntitySelectorConfig(domain=["input_boolean", "switch", "automation"])
        )
        return self.async_show_form(
            step_id="device",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), user_input or old),
            description_placeholders={
                "device": name, "place": str(len(self._done) + 1), "count": str(len(self._chosen))
            },
            errors=errors,
        )  # fmt: skip


class Account:
    """The steps that connect an account: say what is sent, show a code, wait until the person allows it there."""

    settings: dict[str, Any]
    _request: dict[str, Any]
    _server = SERVER
    _account: dict[str, Any]
    _problem: str | None = None
    _task: Task[str] | None = None

    async def _connected(self) -> ConfigFlowResult:
        raise NotImplementedError

    async def async_step_connect(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Say what is sent, then ask for a code."""
        errors: dict[str, str] = {}
        if user_input is not None:
            self.settings[LIVE] = user_input[LIVE]
            self._server = user_input.get("more", {}).get("server", SERVER).strip().rstrip("/")
            if not client.is_ours(self._server):
                errors["base"] = "not_ours"
            else:
                errors = await self._ask()
                if not errors:
                    return await self.async_step_waiting()
        elif self._problem:
            errors["base"], self._problem = self._problem, None
        more = section(
            vol.Schema({vol.Optional("server", default=self._server): sel.TextSelector()}), {"collapsed": True}
        )
        return self.async_show_form(
            step_id="connect",
            data_schema=vol.Schema(
                {_live(self.settings.get(LIVE, True)): sel.BooleanSelector(), vol.Required("more"): more}
            ),
            errors=errors,
        )

    async def _ask(self) -> dict[str, str]:
        try:
            answer = await client.ask(async_get_clientsession(self.hass), self._server, None)
        except client.Refused as no:
            _LOGGER.warning("The account server refused the connection: %s", str(no)[:60])
            return {"base": no.code if no.code in ("too_old", "slow_down") else "no_answer"}
        except client.ServerError as err:
            _LOGGER.warning("The account server could not be asked: %s", err)
            return {"base": err.code}
        code, link = str(answer.get("code")), str(answer.get("link"))
        page = re.fullmatch(r"(https://[^/]+)/[A-Za-z0-9/_-]*", link)
        if (
            answer.get("state") != "waiting"
            or not isinstance(answer.get("request"), str)
            or not re.fullmatch(r"[A-Z0-9-]{4,20}", code)
            or not page
            or not client.is_ours(page[1])
        ):
            return {"base": "no_answer"}
        self._request = answer
        return {}

    async def async_step_waiting(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show the code until the person has decided."""
        if self._task is None:
            self._task = self.hass.async_create_task(self._wait(), "creavision connect")
        if not self._task.done():
            return self.async_show_progress(
                step_id="waiting",
                progress_action="waiting",
                description_placeholders={"code": self._request["code"], "link": self._request["link"]},
                progress_task=self._task,
            )
        outcome = "no_answer" if self._task.exception() else self._task.result()
        self._task = None
        if outcome == "allowed":
            return self.async_show_progress_done(next_step_id="allowed")
        self._problem = outcome
        return self.async_show_progress_done(next_step_id="connect")

    async def _wait(self) -> str:
        """Ask again and again. Returns allowed, refused, expired or no_answer."""
        session = async_get_clientsession(self.hass)
        until = clock.monotonic() + 900  # the server ends a code sooner
        pause = self._request.get("ask_again_s")
        pause = min(max(pause, 2), 60) if isinstance(pause, int) else 5
        wait = pause
        while clock.monotonic() < until:
            await sleep(wait)
            wait = pause
            try:
                answer = await client.ask(session, self._server, self._request["request"])
            except client.Refused as no:
                if no.wait is None:
                    return "no_answer"
                wait = max(no.wait, pause)
                continue
            except client.ServerError:
                continue
            state = answer.get("state")
            if state == "waiting":
                continue
            if state != "allowed":
                return "expired" if state == "expired" else "refused"
            key, address = answer.get("key"), answer.get("address", self._server)
            if not isinstance(key, str) or not 10 <= len(key) <= 200 or not client.is_ours(str(address)):
                return "no_answer"
            self._account = {ACCOUNT_KEY: key, ADDRESS: address}
            return "allowed"
        return "expired"

    async def async_step_allowed(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Keep the key."""
        return await self._connected()

    @callback
    def async_remove(self) -> None:
        """Stop asking when the person closes the window."""
        if self._task:
            self._task.cancel()


class CreavisionConfigFlow(Steps, Account, ConfigFlow, domain=DOMAIN):
    """The first set-up."""

    VERSION = 1

    def __init__(self) -> None:
        """Start with no answers."""
        self.settings = {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Begin with the readings."""
        return await self.async_step_readings()

    async def _after_readings(self) -> ConfigFlowResult:
        return await self.async_step_house()

    async def _after_house(self) -> ConfigFlowResult:
        return await self.async_step_devices()

    async def _finish(self) -> ConfigFlowResult:
        return await self.async_step_account()

    async def async_step_account(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Offer the account."""
        return self.async_show_menu(step_id="account", menu_options=["connect", "later"])

    async def async_step_later(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Go on without an account."""
        return self.async_create_entry(title="Solar", data={}, options=self.settings)

    async def _connected(self) -> ConfigFlowResult:
        if self.source == SOURCE_REAUTH:
            entry = self._get_reauth_entry()
            return self.async_update_reload_and_abort(
                entry, data=self._account, options={**entry.options, LIVE: self.settings[LIVE]}
            )
        return self.async_create_entry(title="Solar", data=self._account, options=self.settings)

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        """The account ended the connection: connect again. Live values stay as they were: off when never asked."""
        self.settings[LIVE] = self._get_reauth_entry().options.get(LIVE, False)
        return await self.async_step_connect()

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> CreavisionOptionsFlow:
        """Everything can be changed later."""
        return CreavisionOptionsFlow(config_entry)


class CreavisionOptionsFlow(Steps, Account, OptionsFlowWithReload):
    """Change one part of the settings."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Start with the answers there are."""
        self.settings = dict(entry.options)
        if entry.data.get(ENDED):  # connected before: what was never asked stays off
            self.settings.setdefault(LIVE, False)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask which part."""
        data = self.config_entry.data
        account = (
            ["live", "disconnect"]
            if data.get(ACCOUNT_KEY)
            else ["connect", "without"]
            if data.get(ENDED)
            else ["connect"]
        )
        return self.async_show_menu(step_id="init", menu_options=["readings", "house", "devices", *account])

    async def async_step_live(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Send live values, or not."""
        if user_input is not None:
            self.settings[LIVE] = user_input[LIVE]
            return await self._finish()
        schema = vol.Schema({_live(self.settings.get(LIVE, False)): sel.BooleanSelector()})
        return self.async_show_form(step_id="live", data_schema=schema)

    @callback
    def _save(self, data: dict[str, Any], options: dict[str, Any] | None = None) -> None:
        for flow in self.hass.config_entries.flow.async_progress_by_handler(DOMAIN):
            if flow["context"].get("source") == SOURCE_REAUTH:
                self.hass.config_entries.flow.async_abort(flow["flow_id"])
        self.hass.config_entries.async_update_entry(
            self.config_entry, data=data, options=options or self.config_entry.options
        )
        self.hass.config_entries.async_schedule_reload(self.config_entry.entry_id)

    async def _connected(self) -> ConfigFlowResult:
        self._save(self._account, self.settings)
        return self.async_abort(reason="connected")

    async def async_step_disconnect(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """End the connection."""
        if user_input is None:
            return self.async_show_form(step_id="disconnect")
        known = await async_end(self.hass, dict(self.config_entry.data))
        return self._forget("disconnected" if known else "disconnected_here")

    async def async_step_without(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """The account ended the connection, and the person leaves it so."""
        return self._forget("disconnected")

    def _forget(self, reason: str) -> ConfigFlowResult:
        data = self.config_entry.data
        self._save({k: v for k, v in data.items() if k not in (ACCOUNT_KEY, ADDRESS, ENDED)})
        return self.async_abort(reason=reason)

    async def _finish(self) -> ConfigFlowResult:
        return self.async_create_entry(data=self.settings)

    _after_readings = _after_house = _finish

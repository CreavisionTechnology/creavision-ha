"""Set-up: pick the readings, check them, describe the house, pick the devices."""

from __future__ import annotations

from typing import Any
from uuid import uuid4

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.const import PERCENTAGE, UnitOfElectricPotential, UnitOfEnergy, UnitOfPower, UnitOfTemperature
from homeassistant.core import callback
from homeassistant.helpers import selector as sel
import voluptuous as vol

from .const import (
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
    ENTITY,
    GRID_INVERTED,
    GRID_POWER,
    HOURS_FROM,
    HOURS_TO,
    HOUSE_POWER,
    INVERTER_W,
    KEY,
    MAX_DEVICES,
    NAME,
    PANELS_KW,
    POWER_ENTITY,
    POWER_W,
    SOLAR_POWER,
    TARGET,
    UPS_LEVEL,
)
from .hub import read
from .rules import ABOVE_UPS
from .words import describe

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
    }
)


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
        return self.async_show_form(
            step_id="device",
            data_schema=self.add_suggested_values_to_schema(vol.Schema(fields), user_input or old),
            description_placeholders={
                "device": name, "place": str(len(self._done) + 1), "count": str(len(self._chosen))
            },
            errors=errors,
        )  # fmt: skip


class CreavisionConfigFlow(Steps, ConfigFlow, domain=DOMAIN):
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
        return self.async_create_entry(title="Solar", data={}, options=self.settings)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> CreavisionOptionsFlow:
        """Everything can be changed later."""
        return CreavisionOptionsFlow(config_entry)


class CreavisionOptionsFlow(Steps, OptionsFlowWithReload):
    """Change one part of the settings."""

    def __init__(self, entry: ConfigEntry) -> None:
        """Start with the answers there are."""
        self.settings = dict(entry.options)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Ask which part."""
        return self.async_show_menu(step_id="init", menu_options=["readings", "house", "devices"])

    async def _finish(self) -> ConfigFlowResult:
        return self.async_create_entry(data=self.settings)

    _after_readings = _after_house = _finish

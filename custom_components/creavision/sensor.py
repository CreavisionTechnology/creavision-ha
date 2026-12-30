"""The numbers of the house."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    RestoreSensor,
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfEnergy, UnitOfPower
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import ENERGY_WRITE_SECONDS, KEY, NAME, STEP_SECONDS
from .entity import CreavisionEntity
from .hub import CreavisionConfigEntry, Hub
from .rules import OFF, RUN, TRY


@dataclass(frozen=True, kw_only=True)
class NowDescription(SensorEntityDescription):
    """A value of this moment."""

    value: Callable[[Hub], float | None]


def _power(key: str, value: Callable[[Hub], float | None]) -> NowDescription:
    return NowDescription(
        key=key,
        translation_key=key,
        device_class=SensorDeviceClass.POWER,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfPower.WATT,
        suggested_display_precision=0,
        value=value,
    )


NOW = (
    _power("solar_power", lambda h: h.readings.solar),
    _power("house_power", lambda h: h.readings.house),
    _power("battery_power", lambda h: h.readings.battery),
    _power("grid_power", lambda h: h.readings.grid),
    NowDescription(
        key="battery_level",
        translation_key="battery_level",
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=0,
        value=lambda h: h.watcher.level,
    ),
    NowDescription(
        key="keep_level",
        translation_key="keep_level",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        suggested_display_precision=0,
        value=lambda h: h.watcher.floor,
    ),
    NowDescription(
        key="spare_energy",
        translation_key="spare_energy",
        device_class=SensorDeviceClass.ENERGY_STORAGE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfEnergy.KILO_WATT_HOUR,
        suggested_display_precision=1,
        value=lambda h: h.watcher.spare_kwh,
    ),
)
ENERGY = (
    "solar",
    "house",
    "grid_import",
    "grid_export",
    "battery_charge",
    "battery_discharge",
    "sun_to_house",
    "grid_to_house",
    "heat_from_sun",
)
DIAGNOSTIC = {"sun_to_house", "grid_to_house"}


class LastCall(CreavisionEntity, SensorEntity):
    """When the account last answered."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "last_call"

    @property
    def available(self) -> bool:
        """Only with an account."""
        return self.hub.link.connected

    @property
    def native_value(self) -> datetime | None:
        """The time."""
        return self.hub.link.last_call

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """When the next call is, and whether there is a plan."""
        link = self.hub.link
        return {"next_call": link.next_call, "waiting_to_be_sent": len(link.quarters.done), "no_plan": link.no_plan}


async def async_setup_entry(
    hass: HomeAssistant, entry: CreavisionConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the sensors of the house and of each device."""
    hub = entry.runtime_data
    entities: list[SensorEntity] = [NowSensor(hub, d) for d in NOW]
    entities += [EnergySensor(hub, name) for name in ENERGY]
    entities.append(LastCall(hub, "last_call"))
    for device in hub.devices:
        entities += [DevicePower(hub, device), EnergySensor(hub, f"device_{device[KEY]}", device), Wish(hub, device)]
    async_add_entities(entities)

    # a device that is no longer picked takes its entities with it
    known = {e.unique_id for e in entities}
    registry = er.async_get(hass)
    for old in er.async_entries_for_config_entry(registry, entry.entry_id):
        if old.domain == "sensor" and old.unique_id not in known:
            registry.async_remove(old.entity_id)


class NowSensor(CreavisionEntity, SensorEntity):
    """A value of this moment."""

    entity_description: NowDescription

    def __init__(self, hub: Hub, description: NowDescription) -> None:
        """Keep the description."""
        super().__init__(hub, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        """The value, rounded so that noise is not stored."""
        value = self.entity_description.value(self.hub)
        if value is None:
            return None
        return round(value) if self.device_class == SensorDeviceClass.POWER else round(value, 1)


class EnergySensor(CreavisionEntity, RestoreSensor):
    """Energy since the integration was set up."""

    _attr_device_class = SensorDeviceClass.ENERGY
    _attr_state_class = SensorStateClass.TOTAL_INCREASING
    _attr_native_unit_of_measurement = UnitOfEnergy.KILO_WATT_HOUR
    _attr_suggested_display_precision = 1

    def __init__(self, hub: Hub, name: str, device: dict | None = None) -> None:
        """Know which count it shows."""
        super().__init__(hub, f"{name}_energy")
        self.name_in_hub = name
        self._steps = 0
        if device:
            self._attr_translation_key = "device_energy"
            self._attr_translation_placeholders = {"device": device[NAME]}
        else:
            self._attr_translation_key = f"{name}_energy"
        if name in DIAGNOSTIC:
            self._attr_entity_category = EntityCategory.DIAGNOSTIC

    async def async_added_to_hass(self) -> None:
        """Go on from the stored count."""
        if (last := await self.async_get_last_sensor_data()) and last.native_value is not None:
            self.hub.energy[self.name_in_hub] = self.hub.energy.get(self.name_in_hub, 0.0) + float(last.native_value)
        await super().async_added_to_hass()

    @callback
    def _hub_stepped(self) -> None:
        """Write once a minute, to spare the database."""
        self._steps += 1
        if self._steps * STEP_SECONDS >= ENERGY_WRITE_SECONDS:
            self._steps = 0
            self.async_write_ha_state()

    @property
    def native_value(self) -> float:
        """The count."""
        return round(self.hub.energy.get(self.name_in_hub, 0.0), 4)


class DevicePower(CreavisionEntity, SensorEntity):
    """What a device takes now."""

    _attr_device_class = SensorDeviceClass.POWER
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_suggested_display_precision = 0
    _attr_translation_key = "device_power"

    def __init__(self, hub: Hub, device: dict) -> None:
        """Take the device's name."""
        super().__init__(hub, f"device_{device[KEY]}_power")
        self.device = device[KEY]
        self._attr_translation_placeholders = {"device": device[NAME]}

    @property
    def native_value(self) -> int:
        """The power."""
        return round(self.hub.drawn[self.device])


class Wish(CreavisionEntity, SensorEntity):
    """What the integration would do with a device."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = [OFF, RUN, TRY]
    _attr_translation_key = "device_wish"

    def __init__(self, hub: Hub, device: dict) -> None:
        """Take the device's name."""
        super().__init__(hub, f"device_{device[KEY]}_wish")
        self.device = device[KEY]
        self._attr_translation_placeholders = {"device": device[NAME]}

    @property
    def native_value(self) -> str:
        """Whether it would run."""
        return self.hub.watcher.decisions[self.device].state

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        """Why."""
        return {"reason": self.hub.watcher.decisions[self.device].reason}

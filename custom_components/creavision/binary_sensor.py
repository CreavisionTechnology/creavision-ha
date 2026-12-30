"""Tells when a reading is missing."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import CreavisionEntity
from .hub import CreavisionConfigEntry


async def async_setup_entry(
    hass: HomeAssistant, entry: CreavisionConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the one entity."""
    async_add_entities([MissingReading(entry.runtime_data, "missing_reading")])


class MissingReading(CreavisionEntity, BinarySensorEntity):
    """On while a needed reading has no value."""

    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "missing_reading"

    @property
    def is_on(self) -> bool:
        """Whether something is missing."""
        return bool(self.hub.missing)

    @property
    def extra_state_attributes(self) -> dict[str, list[str]]:
        """Which readings."""
        return {"readings": sorted(self.hub.missing)}

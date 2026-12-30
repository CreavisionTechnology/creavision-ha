"""What all entities share."""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .hub import Hub


class CreavisionEntity(Entity):
    """An entity that follows the hub."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: Hub, key: str) -> None:
        """Name it after its key."""
        self.hub = hub
        self.key = key
        self._attr_unique_id = f"{hub.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, hub.entry.entry_id)},
            name="Solar",
            manufacturer="Creavision Technology",
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Follow the hub from now on."""
        await super().async_added_to_hass()
        self.async_on_remove(self.hub.async_listen(self._hub_stepped))

    @callback
    def _hub_stepped(self) -> None:
        self.async_write_ha_state()

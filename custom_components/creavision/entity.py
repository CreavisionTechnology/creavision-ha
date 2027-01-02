"""What all entities share."""

from __future__ import annotations

from collections.abc import Iterable

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .hub import CreavisionConfigEntry, Hub


@callback
def remove_old(hass: HomeAssistant, entry: CreavisionConfigEntry, domain: str, entities: Iterable[Entity]) -> None:
    """A device that is no longer picked takes its entities with it."""
    known = {e.unique_id for e in entities}
    registry = er.async_get(hass)
    for old in er.async_entries_for_config_entry(registry, entry.entry_id):
        if old.domain == domain and old.unique_id not in known:
            registry.async_remove(old.entity_id)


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

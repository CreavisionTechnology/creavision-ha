"""For each device the switch that lets it be controlled."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KEY, NAME
from .entity import CreavisionEntity, remove_old
from .hub import CreavisionConfigEntry, Hub


async def async_setup_entry(
    hass: HomeAssistant, entry: CreavisionConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add one for each device."""
    hub = entry.runtime_data
    switches = [MayControl(hub, device) for device in hub.devices]
    async_add_entities(switches)
    remove_old(hass, entry, "switch", switches)


class MayControl(CreavisionEntity, SwitchEntity):
    """Off at first. It keeps its position when the solar plan ends, and then does nothing."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "device_may"

    def __init__(self, hub: Hub, device: dict) -> None:
        """Take the device's name."""
        super().__init__(hub, f"device_{device[KEY]}_may")
        self.device = device[KEY]
        self._attr_translation_placeholders = {"device": device[NAME]}

    @property
    def is_on(self) -> bool:
        """Whether the person lets it."""
        return self.hub.control.devices[self.device].may

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Whether it is controlled now, and if not, why."""
        control = self.hub.control
        return {"controlled_now": control.active(self.device), "why_not": control.problem(self.device)}

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Take the device over."""
        await self.hub.control.async_allow(self.device)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Give it back as it was."""
        await self.hub.control.async_forbid(self.device)

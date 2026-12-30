"""A button that calls the account now."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import CreavisionEntity
from .hub import CreavisionConfigEntry


async def async_setup_entry(
    hass: HomeAssistant, entry: CreavisionConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the button."""
    async_add_entities([UpdateNow(entry.runtime_data, "update_now")])


class UpdateNow(CreavisionEntity, ButtonEntity):
    """Sends what is new and gets a new plan."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "update_now"

    @property
    def available(self) -> bool:
        """Only with an account."""
        return self.hub.link.connected

    async def async_press(self) -> None:
        """Call."""
        await self.hub.link.async_update_now()

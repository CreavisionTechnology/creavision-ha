"""Buttons: call the account now, and for each device run now, stop until tomorrow and follow the sun again."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KEY, NAME
from .entity import CreavisionEntity, remove_old
from .hub import CreavisionConfigEntry, Hub


async def async_setup_entry(
    hass: HomeAssistant, entry: CreavisionConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    """Add the buttons."""
    hub = entry.runtime_data
    buttons: list[ButtonEntity] = [UpdateNow(hub, "update_now")]
    buttons += [DeviceButton(hub, device, what) for device in hub.devices for what in ("run", "stop", "resume")]
    async_add_entities(buttons)
    remove_old(hass, entry, "button", buttons)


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


class DeviceButton(CreavisionEntity, ButtonEntity):
    """What the person wants of a device. The sun waits."""

    def __init__(self, hub: Hub, device: dict, what: str) -> None:
        """Know the device and what is wanted."""
        super().__init__(hub, f"device_{device[KEY]}_{what}")
        self.device, self.what = device[KEY], what
        self._attr_translation_key = f"device_{what}"
        self._attr_translation_placeholders = {"device": device[NAME]}

    @property
    def available(self) -> bool:
        """Only for a device that is controlled."""
        return self.hub.control.active(self.device)

    async def async_press(self) -> None:
        """Do it."""
        control = self.hub.control
        does = {"run": control.async_run, "stop": control.async_stop, "resume": control.async_resume}
        await does[self.what](self.device)

"""Creavision for Home Assistant: a solar dashboard, and spare sun for your heaters.

It switches only devices that the person lets it control, with the solar plan of a Creavision account. Else it watches,
and without an account it sends nothing.
"""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .control import async_leave
from .dashboard import async_setup_dashboard
from .hub import CreavisionConfigEntry, Hub
from .link import async_end, store

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SENSOR, Platform.SWITCH]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Bring the dashboard."""
    await async_setup_dashboard(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CreavisionConfigEntry) -> bool:
    """Start watching the house, and controlling what may be controlled."""
    hub = entry.runtime_data = Hub(hass, entry)
    await hub.link.async_load()
    await hub.control.async_load()
    entry.async_on_unload(hub.async_start())
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(hub.link.async_start())
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CreavisionConfigEntry) -> bool:
    """Switch off what was switched on here, and stop watching."""
    hub = entry.runtime_data
    await hub.control.async_close()
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    await hub.link.async_close()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: CreavisionConfigEntry) -> None:
    """Give the devices back, end the connection with the account, and forget what was kept."""
    await async_leave(hass, entry.entry_id)
    for issue in ("too_old", "update", "clock", "plan_ends", "plan_ended", "live_values"):
        ir.async_delete_issue(hass, DOMAIN, issue)
    await async_end(hass, dict(entry.data))
    await store(hass, entry.entry_id).async_remove()

"""Creavision for Home Assistant: a solar dashboard, and what your heaters would do with spare sun.

This version only watches. It switches nothing and sends nothing.
"""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN
from .dashboard import async_setup_dashboard
from .hub import CreavisionConfigEntry, Hub

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)
PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Bring the dashboard."""
    await async_setup_dashboard(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: CreavisionConfigEntry) -> bool:
    """Start watching the house."""
    hub = entry.runtime_data = Hub(hass, entry)
    entry.async_on_unload(hub.async_start())
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: CreavisionConfigEntry) -> bool:
    """Stop watching."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

"""The one question to a home that was connected before the live values existed."""

from __future__ import annotations

from typing import Any

from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector as sel
import voluptuous as vol

from .const import LIVE


class LiveValuesFlow(RepairsFlow):
    """Ask whether to send live values, and keep the answer."""

    def __init__(self, entry_id: str) -> None:
        """Remember the home."""
        self._entry_id = entry_id

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Begin. What comes here is the data of the issue, not an answer."""
        return await self.async_step_choose()

    async def async_step_choose(self, user_input: dict[str, Any] | None = None) -> FlowResult:
        """Say what would be sent. The switch is off until the person turns it on."""
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry and user_input is not None:
            self.hass.config_entries.async_update_entry(entry, options={**entry.options, LIVE: user_input[LIVE]})
            if hub := getattr(entry, "runtime_data", None):
                hub.link.live.offer(hub.link.live.every)
            return self.async_create_entry(data={})
        return self.async_show_form(
            step_id="choose", data_schema=vol.Schema({vol.Required(LIVE, default=False): sel.BooleanSelector()})
        )


async def async_create_fix_flow(hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None) -> RepairsFlow:
    """Answer the only question there is."""
    return LiveValuesFlow(data["entry_id"])

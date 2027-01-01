"""Serves the dashboard and tells it which entities belong to it."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
import voluptuous as vol

from .const import (
    BATTERY_KWH,
    CAUTIOUS_LEVEL,
    DOMAIN,
    ENTITY,
    KEY,
    NAME,
    PANELS_KW,
    POWER_W,
    UPS_LEVEL,
    VERSION,
)
from .hub import Hub

URL = "/creavision/solar.js"


async def async_setup_dashboard(hass: HomeAssistant) -> None:
    """Serve the script and load it with the frontend."""
    path = str(Path(__file__).parent / "frontend" / "solar.js")
    await hass.http.async_register_static_paths([StaticPathConfig(URL, path, True)])
    add_extra_js_url(hass, f"{URL}?v={VERSION}")
    websocket_api.async_register_command(hass, ws_solar)


@callback
@websocket_api.websocket_command({vol.Required("type"): "creavision/solar"})
def ws_solar(hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Answer which entities the dashboard shows."""
    entries = hass.config_entries.async_loaded_entries(DOMAIN)
    if not entries:
        connection.send_result(msg["id"], None)
        return
    entry = entries[0]
    prefix = f"{entry.entry_id}_"
    entities = {
        e.unique_id.removeprefix(prefix): e.entity_id
        for e in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        if not e.disabled
    }
    hub = entry.runtime_data
    connection.send_result(
        msg["id"],
        {
            "entities": entities,
            "devices": [
                {"key": d[KEY], "name": d[NAME], "entity": d[ENTITY], "power": d[POWER_W]} for d in hub.devices
            ],
            "plan": _plan(hub),
            "account": {
                "connected": hub.link.connected,
                "no_plan": hub.link.no_plan,
                "paid": hub.link.may_control,
                "ended": hub.link.paid_until is not None and not hub.link.may_control,
            },
            "settings": {k: hub.options.get(k) for k in (BATTERY_KWH, UPS_LEVEL, CAUTIOUS_LEVEL, PANELS_KW)},
        },
    )


def _plan(hub: Hub) -> dict[str, Any] | None:
    """The plan for the dashboard. As in the rules, heaters never take the battery under the UPS level."""
    plan = hub.link.plan
    if plan is None:
        return None
    ups = hub.options[UPS_LEVEL]
    return {"from": plan.start.isoformat(), "keep": [max(k, ups) for k in plan.keep], "sun": plan.sun}

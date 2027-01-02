"""The file people attach to a bug report. No names, no entity ids and no place."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from .const import DEVICES, ENTITY, KEY, NAME, OTHER, POWER_ENTITY, VERSION
from .hub import CreavisionConfigEntry


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: CreavisionConfigEntry) -> dict[str, Any]:
    """Return the settings and the last step."""
    hub = entry.runtime_data
    hidden = {KEY, NAME, ENTITY, POWER_ENTITY, OTHER}
    settings = {k: "chosen" if isinstance(v, str) else v for k, v in hub.options.items() if k != DEVICES}
    return {
        "version": VERSION,
        "settings": settings,
        "devices": [
            {
                "kind": d[ENTITY].split(".")[0],
                "measured": bool(d.get(POWER_ENTITY)),
                **{k: v for k, v in d.items() if k not in hidden},
                "draws": round(hub.drawn[d[KEY]]),
                "controlled": hub.control.active(d[KEY]),
                "why_not": hub.control.problem(d[KEY]),
                "switched_on_here": hub.control.devices[d[KEY]].on,
                "paused": hub.control.devices[d[KEY]].pause,
                "would": asdict(hub.watcher.decisions[d[KEY]]),
            }
            for d in hub.devices
        ],
        "readings": asdict(hub.readings),
        "missing": sorted(hub.missing),
        "flows": asdict(hub.flows),
        "debt": round(hub.watcher.debt, 2),
        "account": {
            "connected": hub.link.connected,
            "last_call": hub.link.last_call,
            "next_call": hub.link.next_call,
            "live": hub.link.live.on,
            "live_every": hub.link.live.every,
            "last_live": hub.link.live.last,
            "quarters_kept": len(hub.link.quarters.done),
            "no_plan": hub.link.no_plan,
            "paid_until": hub.link.paid_until,
            "plan": {k: hub.link.plan.raw[k] for k in ("made_at", "from", "keep_pct")} if hub.link.plan else None,
        },
    }

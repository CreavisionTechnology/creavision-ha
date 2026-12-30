"""The integration in a real Home Assistant core with a made-up house."""

from datetime import timedelta
import json
from pathlib import Path
import re
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import State
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
    mock_restore_cache_with_extra_data,
)

from .conftest import HOUSE, READINGS, show

ROOT = Path(__file__).parents[1] / "custom_components" / "creavision"


class Clock:
    """Moves Home Assistant's time and the hub's together."""

    def __init__(self, hass, freezer):
        self.hass, self.freezer, self.seconds = hass, freezer, 1000.0

    async def go(self, seconds):
        for _ in range(0, seconds, 10):
            self.seconds += 10
            self.freezer.tick(timedelta(seconds=10))
            async_fire_time_changed(self.hass, dt_util.utcnow())
            await self.hass.async_block_till_done()


@pytest.fixture
async def clock(hass, freezer):
    freezer.move_to("2030-01-10 12:00:00+00:00")
    c = Clock(hass, freezer)
    with patch("custom_components.creavision.hub.clock.monotonic", lambda: c.seconds):
        yield c


@pytest.fixture
async def ready(hass):
    """The parts of Home Assistant that the integration builds on."""
    with patch("homeassistant.components.frontend.async_setup", return_value=True):
        hass.data["frontend_extra_module_url"] = set()
        assert await async_setup_component(hass, "http", {})
        assert await async_setup_component(hass, "websocket_api", {})
        yield


async def start(hass, entry):
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def value(hass, entry, key, domain="sensor"):
    entity = er.async_get(hass).async_get_entity_id(domain, "creavision", f"{entry.entry_id}_{key}")
    return hass.states.get(entity)


async def test_set_up_from_the_first_step_to_the_last(hass, ready, clock):
    show(hass, battery=-500)
    flow = hass.config_entries.flow
    step = await flow.async_init("creavision", context={"source": "user"})
    assert step["step_id"] == "readings"
    some = {k: v for k, v in READINGS.items() if k != "battery_power"}
    step = await flow.async_configure(step["flow_id"], some)
    assert step["errors"] == {"base": "battery_power_missing"}
    step = await flow.async_configure(step["flow_id"], READINGS)
    assert step["step_id"] == "check"
    assert "The battery gives 500 W." in step["description_placeholders"]["now"]
    # the wrong way round: turn it, read it again, go on
    step = await flow.async_configure(step["flow_id"], {"battery_inverted": True})
    assert "The battery is charging with 500 W." in step["description_placeholders"]["now"]
    step = await flow.async_configure(step["flow_id"], {"battery_inverted": True})
    assert step["step_id"] == "house"
    step = await flow.async_configure(step["flow_id"], {**HOUSE, "cautious_level": 32})
    assert step["errors"] == {"cautious_level": "cautious_too_low"}
    step = await flow.async_configure(step["flow_id"], HOUSE)
    assert step["step_id"] == "devices"
    step = await flow.async_configure(step["flow_id"], {"devices": [f"switch.example_{i}" for i in range(5)]})
    assert step["errors"] == {"devices": "too_many_devices"}
    step = await flow.async_configure(step["flow_id"], {"devices": ["climate.example_room", "switch.example_boiler"]})
    assert step["step_id"] == "device"
    step = await flow.async_configure(
        step["flow_id"], {"name": "Room", "power_w": 900, "climate_mode": "heat", "target": 23}
    )
    assert step["description_placeholders"]["device"] == "Example boiler"
    boiler = {"name": "Boiler", "power_w": 1500, "hours_from": "09:00:00"}
    step = await flow.async_configure(step["flow_id"], boiler)
    assert step["errors"] == {"base": "hours_incomplete"}
    step = await flow.async_configure(step["flow_id"], {**boiler, "hours_to": "18:00:00"})
    assert step["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    saved = step["result"].options
    assert [d["name"] for d in saved["devices"]] == ["Room", "Boiler"]
    assert saved["battery_inverted"] is True
    assert step["result"].state is ConfigEntryState.LOADED
    again = await flow.async_init("creavision", context={"source": "user"})
    assert again["reason"] == "single_instance_allowed"


async def test_it_watches_and_switches_nothing(hass, ready, clock, entry):
    calls = [async_mock_service(hass, d, s) for d in ("switch", "climate") for s in ("turn_on", "turn_off")]
    calls.append(async_mock_service(hass, "climate", "set_temperature"))
    show(hass)
    await start(hass, entry)
    await clock.go(300)
    assert value(hass, entry, "device_aaaa_wish").state == "would_run"
    assert value(hass, entry, "device_bbbb_wish").state == "would_run"
    show(hass, level=40, sun=0, battery=-400)
    await clock.go(30)
    wish = value(hass, entry, "device_aaaa_wish")
    assert (wish.state, wish.attributes["reason"]) == ("off", "keep")
    assert not any(calls)


async def test_energy_is_counted(hass, ready, clock, entry):
    show(hass, sun=3600, house=1900, battery=1700, boiler="on")
    await start(hass, entry)
    await clock.go(3600)
    kwh = {
        k: float(value(hass, entry, f"{k}_energy").state) for k in ("solar", "house", "battery_charge", "grid_import")
    }
    assert kwh == pytest.approx({"solar": 3.6, "house": 1.9, "battery_charge": 1.7, "grid_import": 0}, abs=0.02)
    assert float(value(hass, entry, "device_aaaa_energy").state) == pytest.approx(1.5, abs=0.02)
    assert float(value(hass, entry, "heat_from_sun_energy").state) == pytest.approx(1.5, abs=0.02)


async def test_the_count_goes_on_after_a_restart(hass, ready, clock, entry):
    show(hass, sun=0, house=0, battery=0)
    entity = "sensor.solar_sun_energy"
    er.async_get(hass).async_get_or_create(
        "sensor", "creavision", "example_solar_energy", suggested_object_id="solar_sun_energy"
    )
    mock_restore_cache_with_extra_data(
        hass, [(State(entity, "12.5"), {"native_value": 12.5, "native_unit_of_measurement": "kWh"})]
    )
    await start(hass, entry)
    assert float(value(hass, entry, "solar_energy").state) == 12.5


async def test_a_missing_reading_is_named_after_two_minutes(hass, ready, clock, entry):
    show(hass)
    await start(hass, entry)
    hass.states.async_set("sensor.example_house", "unavailable")
    await clock.go(60)
    assert value(hass, entry, "missing_reading", "binary_sensor").state == "off"
    await clock.go(90)
    missing = value(hass, entry, "missing_reading", "binary_sensor")
    assert (missing.state, missing.attributes["readings"]) == ("on", ["house_power"])
    assert value(hass, entry, "device_aaaa_wish").attributes["reason"] == "missing"


async def test_units_and_currents(hass, ready, clock, entry, options):
    del options["battery_power"]
    options |= {
        "battery_charge_current": "sensor.example_amps",
        "battery_voltage": "sensor.example_volts",
        "grid_power": "sensor.example_grid",
        "grid_inverted": True,
    }
    entry = type(entry)(domain="creavision", title="Solar", data={}, options=options, entry_id="example")
    show(hass)
    hass.states.async_set("sensor.example_sun", 3.4, {"unit_of_measurement": "kW"})
    hass.states.async_set("sensor.example_amps", -10, {"unit_of_measurement": "A"})
    hass.states.async_set("sensor.example_volts", 52, {"unit_of_measurement": "V"})
    hass.states.async_set("sensor.example_grid", -0.2, {"unit_of_measurement": "kW"})
    await start(hass, entry)
    assert value(hass, entry, "solar_power").state == "3400"
    assert value(hass, entry, "battery_power").state == "-520"
    assert value(hass, entry, "grid_power").state == "200"


async def test_changing_the_devices_keeps_the_history_of_the_others(hass, ready, clock, entry):
    show(hass)
    await start(hass, entry)
    options = hass.config_entries.options
    step = await options.async_init(entry.entry_id)
    step = await options.async_configure(step["flow_id"], {"next_step_id": "devices"})
    step = await options.async_configure(step["flow_id"], {"devices": ["switch.example_boiler"]})
    step = await options.async_configure(step["flow_id"], {"name": "Tank", "power_w": 2000})
    assert step["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["devices"][0]["key"] == "aaaa"
    assert entry.options["solar_power"] == "sensor.example_sun"
    assert value(hass, entry, "device_aaaa_power")
    registry = er.async_get(hass)
    assert not registry.async_get_entity_id("sensor", "creavision", "example_device_bbbb_power")


async def test_the_dashboard_learns_its_entities(hass, ready, clock, entry, hass_ws_client):
    show(hass)
    await start(hass, entry)
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "creavision/solar"})
    answer = (await ws.receive_json())["result"]
    assert [d["name"] for d in answer["devices"]] == ["Boiler", "Room"]
    assert hass.states.get(answer["entities"]["solar_power"]).state == "3400"
    assert await hass.config_entries.async_unload(entry.entry_id)
    await ws.send_json_auto_id({"type": "creavision/solar"})
    assert (await ws.receive_json())["result"] is None


async def test_diagnostics_hold_no_names(hass, ready, clock, entry):
    from custom_components.creavision.diagnostics import async_get_config_entry_diagnostics

    show(hass)
    await start(hass, entry)
    text = json.dumps(await async_get_config_entry_diagnostics(hass, entry), default=str)
    assert "3400" in text
    for private in ("example", "Boiler", "Room", "aaaa"):
        assert private not in text


def _keys(d, before=""):
    return {k for a, b in d.items() for k in (_keys(b, f"{before}{a}.") if isinstance(b, dict) else {before + a})}


def test_both_languages_say_the_same_things():
    en, ro = (json.loads((ROOT / "translations" / f"{x}.json").read_text()) for x in ("en", "ro"))
    assert _keys(en) == _keys(ro)
    script = (ROOT / "frontend" / "solar.js").read_text()
    words = script.split("const TEXT = {")[1].split("\n};")[0]
    first, second = words.split("\n  ro: {")
    find = re.compile(r"(?:^|[ ,{])(\w+): \"", re.M)
    assert set(find.findall(first)) == set(find.findall(second))


def test_it_calls_nobody():
    for file in ROOT.rglob("*"):
        if file.suffix in (".py", ".js"):
            text = file.read_text()
            assert not re.search(
                r"aiohttp|async_get_clientsession|requests\.|urllib|\bfetch\(|XMLHttpRequest|WebSocket\(", text
            )
    assert json.loads((ROOT / "manifest.json").read_text())["requirements"] == []

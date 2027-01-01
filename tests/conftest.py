"""What the tests share: a made-up house."""

from datetime import timedelta
from unittest.mock import patch

from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

READINGS = {
    "battery_level": "sensor.example_battery",
    "solar_power": "sensor.example_sun",
    "house_power": "sensor.example_house",
    "battery_power": "sensor.example_battery_power",
}
HOUSE = {"battery_kwh": 10.0, "ups_level": 30.0, "cautious_level": 80.0, "inverter_w": 5000.0, "panels_kw": 5.0}
DEVICES = [
    {"key": "aaaa", "entity": "switch.example_boiler", "name": "Boiler", "power_w": 1500.0},
    {
        "key": "bbbb",
        "entity": "climate.example_room",
        "name": "Room",
        "power_w": 900.0,
        "climate_mode": "heat",
        "target": 23.0,
    },
]


@pytest.fixture(autouse=True)
def _custom(enable_custom_integrations):
    """Let Home Assistant load the integration from this repository."""


@pytest.fixture
def options():
    """The settings of the made-up house."""
    return {**READINGS, "battery_inverted": False, **HOUSE, "devices": [dict(d) for d in DEVICES]}


@pytest.fixture
def entry(options):
    """A finished set-up."""
    return MockConfigEntry(domain="creavision", title="Solar", data={}, options=options, entry_id="example")


def show(hass, sun=3400, house=400, battery=3000, level=90, **more):
    """Set the readings of the made-up house."""
    watts = {"unit_of_measurement": "W", "device_class": "power"}
    hass.states.async_set("sensor.example_sun", sun, watts)
    hass.states.async_set("sensor.example_house", house, watts)
    hass.states.async_set("sensor.example_battery_power", battery, watts)
    hass.states.async_set("sensor.example_battery", level, {"unit_of_measurement": "%", "device_class": "battery"})
    hass.states.async_set("switch.example_boiler", more.get("boiler", "off"), {"friendly_name": "Example boiler"})
    hass.states.async_set("climate.example_room", more.get("room", "off"), {"current_temperature": 20.5})


class Clock:
    """Moves Home Assistant's time and the hub's together."""

    def __init__(self, hass, freezer):
        self.hass, self.freezer, self.seconds = hass, freezer, 1000.0
        self.reporting = True
        self.silent = set()

    async def go(self, seconds):
        for _ in range(0, seconds, 10):
            self.seconds += 10
            self.freezer.tick(timedelta(seconds=10))
            if self.reporting:  # as a live sensor does, also when its number stays the same
                for s in self.hass.states.async_all("sensor"):
                    if s.entity_id.startswith("sensor.example_") and s.entity_id not in self.silent:
                        self.hass.states.async_set(s.entity_id, s.state, s.attributes)
            async_fire_time_changed(self.hass, dt_util.utcnow())
            await self.hass.async_block_till_done()


@pytest.fixture
async def clock(hass, freezer):
    freezer.move_to("2030-01-10 12:00:00+00:00")
    c = Clock(hass, freezer)

    async def no_wait(_seconds):
        """Time stands still here, so a real sleep would never end."""

    with (
        patch("custom_components.creavision.hub.clock.monotonic", lambda: c.seconds),
        patch("custom_components.creavision.control.sleep", no_wait),
    ):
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

"""What the tests share: a made-up house."""

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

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

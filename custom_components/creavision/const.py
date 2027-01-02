"""Names used in more than one file."""

from __future__ import annotations

DOMAIN = "creavision"
VERSION = "0.5.0"

STEP_SECONDS = 10
ENERGY_WRITE_SECONDS = 60
MAX_DEVICES = 4

# Readings
BATTERY_LEVEL = "battery_level"
SOLAR_POWER = "solar_power"
HOUSE_POWER = "house_power"
BATTERY_POWER = "battery_power"
CHARGE_CURRENT = "battery_charge_current"
DISCHARGE_CURRENT = "battery_discharge_current"
BATTERY_VOLTAGE = "battery_voltage"
CHARGE_LIMIT = "charge_limit_voltage"
GRID_POWER = "grid_power"
BATTERY_INVERTED = "battery_inverted"
GRID_INVERTED = "grid_inverted"

# The house
BATTERY_KWH = "battery_kwh"
UPS_LEVEL = "ups_level"
CAUTIOUS_LEVEL = "cautious_level"
INVERTER_W = "inverter_w"
PANELS_KW = "panels_kw"
SURPLUS = "surplus"  # what becomes of the sun that is left: one of the three below
NOT_SOLD = "not_sold"
BATTERY_FIRST = "battery_first"
HEATERS_FIRST = "heaters_first"

# Devices
DEVICES = "devices"
KEY = "key"
ENTITY = "entity"
NAME = "name"
POWER_W = "power_w"
POWER_ENTITY = "power_entity"
HOURS_FROM = "hours_from"
HOURS_TO = "hours_to"
CLIMATE_MODE = "climate_mode"
TARGET = "target"
STAYS_ON = "stays_on_understood"  # the person knows that a plug without an off timer stays on after a crash
OTHER = "other_control"  # a switch of another automation; while it is on, that one controls the device
TIMER_BUTTON = "on for 5 minutes"  # a plug with this button goes off by itself

# The account, kept in the entry's data
ACCOUNT_KEY = "account_key"
ADDRESS = "address"
ENDED = "ended"
LIVE = "live_values"  # in the options: the person's yes or no to live values, missing when never asked
SERVER = "https://connect.iot.creavision.tech"

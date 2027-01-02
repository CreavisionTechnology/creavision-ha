"""Homes that sell to the grid: what would be sold goes into the heaters first."""

from datetime import time
from random import Random

import pytest

from custom_components.creavision.rules import Heater, House, Readings, Watcher

BOILER = Heater("boiler", 2000)
ROOM = Heater("room", 900, climate=True)
NOON = time(12)


class Home:
    """A made-up house on the grid: sun, a battery that takes 2.5 kW at most, and heaters that are really switched."""

    def __init__(self, *heaters, heaters_first=False, level=50.0, controlled=True, keep=80):
        self.heaters = heaters or (BOILER,)
        self.w = Watcher(House(10, 30, keep, 8000, sells=True, heaters_first=heaters_first), list(self.heaters))
        if controlled:
            self.w.controlled = {h.key for h in self.heaters}
        self.level, self.t, self.hot, self.changes = level, 1000, set(), 0
        self.bought = self.sold = 0.0

    def go(self, seconds, sun, house=400):
        for _ in range(seconds // 10):
            drawn = {
                h.key: h.power_w if h.key in self.w.controlled and self.on(h) and h.key not in self.hot else 0.0
                for h in self.heaters
            }
            used = house + sum(drawn.values())
            left = sun - used
            battery = min(left, 2500.0, 2500.0 if self.level < 100 else 0.0)
            if self.level <= 30:
                battery = max(battery, 0.0)
            self.grid = battery - left
            self.battery = battery
            self.level = min(100.0, self.level + battery * 10 / 3.6e6 / 10 * 100)
            self.bought += max(self.grid, 0) / 360
            self.sold += max(-self.grid, 0) / 360
            before = [self.on(h) for h in self.heaters]
            self.w.step(self.t, NOON, "day", Readings(sun, used, battery, self.grid, self.level), drawn)
            self.changes += before != [self.on(h) for h in self.heaters]
            self.t += 10
        return {k: (d.state, d.reason) for k, d in self.w.decisions.items()}

    def on(self, heater):
        return self.w.running(heater.key)


def test_it_starts_after_two_minutes_of_enough_to_sell():
    home = Home()
    assert home.go(110, sun=5000)["boiler"] == ("off", "sun")  # the battery takes 2.5 kW, 2.1 kW are sold
    assert home.go(60, sun=5000)["boiler"] == ("runs", "surplus")
    home.go(60, sun=5000)
    assert home.battery == 2500  # the battery charges as before
    assert home.grid == pytest.approx(-100)


def test_less_than_its_power_is_not_enough():
    assert Home().go(1800, sun=4800)["boiler"] == ("off", "sun")


def test_it_goes_on_under_the_level_to_keep_as_long_as_the_sun_lasts():
    home = Home()
    home.go(3000, sun=5200)
    assert home.on(BOILER)
    assert home.level < 80
    assert home.changes == 1


def test_it_stops_when_it_slows_the_battery_down():
    home = Home()
    home.go(600, sun=5200)
    assert home.go(60, sun=4500)["boiler"][0] == "runs"  # a cloud
    assert home.go(120, sun=4500)["boiler"] == ("off", "sun")


def test_heaters_first_takes_from_the_charging_and_not_from_the_battery():
    home = Home(heaters_first=True)
    home.go(200, sun=2700)
    assert home.on(BOILER)
    assert home.battery == pytest.approx(300)
    home.go(600, sun=2200)
    assert not home.on(BOILER)  # the battery would have to give 200 W


def test_a_run_lasts_five_minutes_but_not_at_the_ups_level():
    home = Home()
    home.go(130, sun=5200)
    home.go(200, sun=400)
    assert home.on(BOILER)
    home.go(200, sun=400)
    assert not home.on(BOILER)
    home = Home()
    home.go(130, sun=5200)
    home.level = 29
    assert home.go(10, sun=5200)["boiler"] == ("off", "ups")


def test_the_second_starts_only_on_what_the_first_leaves():
    home = Home(BOILER, ROOM)
    home.go(600, sun=5200)
    assert (home.on(BOILER), home.on(ROOM)) == (True, False)
    home.go(800, sun=6000)
    assert home.on(ROOM)
    assert home.go(400, sun=5200)["boiler"][0] == "runs"
    assert home.go(600, sun=5200)["room"][0] == "off"  # the least important first


def test_a_hot_boiler_leaves_its_sun_to_the_next():
    home = Home(BOILER, ROOM)
    home.go(600, sun=5200)
    home.hot.add("boiler")
    home.go(400, sun=5200)
    assert home.on(ROOM)


def test_a_full_battery_hides_nothing_here():
    home = Home(level=100.0, keep=100)
    assert home.go(1800, sun=2200)["boiler"] == ("off", "sun")  # 1.8 kW are sold, and nothing more is there
    assert not home.w.full
    assert home.go(300, sun=2500)["boiler"] == ("runs", "surplus")


def test_without_a_battery_percent_only_what_would_be_sold_counts():
    w = Watcher(House(10, 30, 80, 8000, sells=True), [BOILER])
    for t in range(1000, 1200, 10):
        w.step(t, NOON, "day", Readings(5000, 400, 2500, -2100, None), {"boiler": 0.0})
    assert w.decisions["boiler"].reason == "surplus"


def test_a_watched_device_is_worked_out_the_same_and_takes_nothing_off_the_battery():
    home = Home(controlled=False)
    assert home.go(600, sun=5200)["boiler"] == ("would_run", "surplus")
    assert home.w.debt == 0
    assert home.go(300, sun=4300)["boiler"] == ("off", "sun")


@pytest.mark.parametrize("heaters_first", [False, True])
def test_days_with_clouds(heaters_first):
    """Little is bought, the heaters do not click, and the battery never falls under the UPS level for them."""
    chance = Random(7)
    for _ in range(20):
        home = Home(BOILER, ROOM, heaters_first=heaters_first, level=chance.uniform(35, 70))
        sun = 3000.0
        for _ in range(8 * 12):
            sun = min(max(sun + chance.gauss(0, 900), 200), 7000)
            home.go(300, sun=sun, house=chance.choice((300, 400, 900)))
            assert not (home.level <= 30 and any(home.on(h) for h in home.heaters))
        assert home.changes <= 8 * 6
        assert home.bought < 300  # Wh


@pytest.mark.parametrize("heaters_first", [False, True])
def test_a_stuck_grid_meter_does_not_empty_the_battery(heaters_first):
    w = Watcher(House(10, 30, 80, 8000, sells=True, heaters_first=heaters_first), [BOILER])
    w.controlled = {"boiler"}
    ran = 0
    for i in range(3 * 360):
        real = 2000.0 if w.running("boiler") else 0.0
        used = 400 + real
        sun = 7000.0 if i < 360 else 0.0
        battery = min(sun - used, 2500.0)
        w.step(1000 + i * 10, NOON, "day", Readings(sun, used, battery, -4000.0, 75.0), {"boiler": real})
        ran += w.running("boiler") and i >= 360 + 30
    assert not ran


@pytest.mark.parametrize("heaters_first", [False, True])
def test_a_grid_reading_the_wrong_way_round_starts_nothing(heaters_first):
    w = Watcher(House(10, 30, 80, 8000, sells=True, heaters_first=heaters_first), [BOILER])
    w.controlled = {"boiler"}
    for i in range(360):
        w.step(1000 + i * 10, NOON, "day", Readings(0.0, 3400.0, 0.0, -3400.0, 75.0), {"boiler": 0.0})
        assert not w.running("boiler")


def test_a_home_that_exports_but_does_not_say_so_is_reckoned_as_before():
    w = Watcher(House(10, 30, 30, 8000), [BOILER])
    for i in range(360):
        w.step(1000 + i * 10, NOON, "day", Readings(6000.0, 400.0, 2500.0, -3100.0, 75.0), {"boiler": 0.0})
    assert w.running("boiler")
    assert w.debt > 15  # 2 kW for an hour out of 10 kWh

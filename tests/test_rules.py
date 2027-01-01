"""The rules, on a made-up house with a 10 kWh battery, UPS at 30 % and 80 % to keep."""

from datetime import time
import math
from random import Random

import pytest

from custom_components.creavision.rules import Decision, Heater, House, Readings, Watcher, flows, grid_from_rest

BOILER = Heater("boiler", 1500)
ROOM = Heater("room", 900, climate=True)
NOON = time(12)


def watcher(*heaters, limit=None):
    return Watcher(House(10, 30, 80, 5000, limit), list(heaters or (BOILER, ROOM)))


def now(level=90, sun=3400, house=400, battery=None, grid=0.0, voltage=None):
    return Readings(sun, house, sun - house if battery is None else battery, grid, level, voltage)


def run(w, r, seconds, start=0, at=NOON, drawn=None):
    for t in range(start, start + seconds + 1, 10):
        w.step(t, at, "day", r, drawn or {h.key: 0.0 for h in w.heaters})
    return {k: (d.state, d.reason) for k, d in w.decisions.items()}


def test_spare_sun_runs_the_most_important_first_and_the_next_two_minutes_later():
    w = watcher()
    assert run(w, now(), 0) == {"boiler": ("would_run", "spare"), "room": ("off", "wait")}
    assert run(w, now(), 120, start=10)["room"] == ("would_run", "spare")


@pytest.mark.parametrize(
    ("reading", "reason"),
    [
        (now(level=79), "keep"),
        (now(level=83), "keep"),  # 0.3 kWh, less than 15 minutes of 1.5 kW
        (now(level=34), "ups"),
        (now(level=30), "ups"),
        (now(sun=1500), "sun"),
        (now(grid=101.0), "buying"),
        (now(sun=6000, house=2600, battery=3400), "inverter"),
    ],
)
def test_reasons_to_stay_off(reading, reason):
    assert run(watcher(BOILER), reading, 0)["boiler"] == ("off", reason)


def test_next_in_line_when_the_sun_covers_only_the_first():
    assert run(watcher(), now(sun=2000), 300)["room"] == ("off", "next")


def test_a_heater_that_really_runs_is_not_taken_for_house_use():
    r = now(house=1900, sun=3400, battery=1500)
    assert run(watcher(BOILER), r, 0, drawn={"boiler": 1500.0})["boiler"] == ("would_run", "spare")


def test_it_stops_at_the_level_to_keep():
    w = watcher(BOILER)
    run(w, now(), 1200)
    assert run(w, now(level=80), 10, start=1210)["boiler"] == ("off", "keep")


def test_buying_stops_after_a_minute_the_least_important_first():
    w = watcher()
    run(w, now(), 1300)
    bought = now(grid=300.0)
    assert run(w, bought, 50, start=1310)["room"][0] == "would_run"
    after = run(w, bought, 10, start=1370)
    assert after["room"] == ("off", "buying")
    assert after["boiler"][0] == "would_run"


def test_after_a_short_run_it_waits_15_minutes_then_longer():
    w = watcher(BOILER)
    run(w, now(), 60)
    run(w, now(level=70), 0, start=70)
    assert run(w, now(), 880, start=80)["boiler"] == ("off", "wait")
    assert run(w, now(), 10, start=980)["boiler"][0] == "would_run"
    run(w, now(level=70), 0, start=1000)
    assert run(w, now(), 1780, start=1010)["boiler"] == ("off", "wait")


def test_what_it_would_have_used_is_taken_off_the_battery():
    w = watcher(BOILER)
    r = now(sun=2000)  # 1.6 kW charge the real battery, 1.5 kW would go to the boiler
    run(w, r, 3600)
    assert w.debt == pytest.approx(10, abs=0.1)
    assert w.decisions["boiler"] == Decision("off", "keep")  # after 40 minutes 90 - 10 is not above 80
    w.step(3610, time(0), "next day", r, {"boiler": 0.0})
    assert w.debt == 0


def test_a_full_battery_is_a_reason_to_try():
    full = now(level=100, sun=400, house=400, battery=0)
    w = Watcher(House(10, 30, 100, 5000), [BOILER])
    assert run(w, full, 0)["boiler"] == ("would_try", "full")
    night = now(level=100, sun=0, house=400, battery=-400)
    assert run(watcher(BOILER), night, 0)["boiler"][0] == "off"


def test_the_charge_limit_counts_after_five_quiet_minutes():
    w = watcher(BOILER, limit=54.0)
    r = now(level=78, sun=400, house=400, battery=0, voltage=53.9)
    assert run(w, r, 290)["boiler"] == ("off", "keep")
    assert run(w, r, 20, start=300)["boiler"] == ("would_try", "full")


def test_a_missing_reading_turns_all_off():
    w = watcher()
    run(w, now(), 200)
    r = now()
    r.house = None
    assert set(run(w, r, 0, start=210).values()) == {("off", "missing")}


def test_a_silent_battery_percent_is_counted_on_for_six_hours():
    w = watcher(BOILER)
    run(w, now(level=50, battery=0), 0)
    r = now(battery=1000)
    r.level = None
    run(w, r, 3600, start=10)
    assert w.level == pytest.approx(60, abs=0.1)
    assert run(w, r, 6 * 3600, start=3620)["boiler"] == ("off", "level")
    assert w.level is None
    assert w.spare_kwh is None


def test_hours_may_pass_midnight():
    h = Heater("x", 100, hours=(time(22), time(6)))
    assert h.allowed(time(23)) and h.allowed(time(5)) and not h.allowed(time(12))
    w = watcher(Heater("x", 100, hours=(time(9), time(18))))
    assert run(w, now(), 0, at=time(8))["x"] == ("off", "hours")


def test_a_climate_device_runs_ten_minutes_at_least():
    w = watcher(ROOM)
    run(w, now(), 60)
    assert run(w, now(level=79), 100, start=70)["room"][0] != "off"
    assert run(w, now(level=79), 0, start=610)["room"] == ("off", "keep")


def test_power_is_split_without_losing_any():
    f = flows(Readings(solar=1000, house=1500, battery=-300, grid=200))
    assert (f.sun_to_house, f.battery_to_house, f.grid_to_house) == (1000, 300, 200)
    f = flows(Readings(solar=3400, house=400, battery=2000, grid=-1000))
    assert (f.sun_to_house, f.sun_to_battery, f.sun_to_grid) == (400, 2000, 1000)
    f = flows(Readings(solar=0, house=500, battery=1000, grid=1500))
    assert (f.grid_to_house, f.grid_to_battery) == (500, 1000)


def test_the_grid_is_worked_out_and_noise_is_not_bought():
    assert grid_from_rest(0, 500, -480) == 0
    assert grid_from_rest(0, 500, 300) == 800
    assert grid_from_rest(3000, 500, 2000) == 0


def test_a_watched_heater_never_holds_back_a_controlled_one():
    w = watcher(Heater("room", 2000), Heater("boiler", 2000))
    w.controlled = {"boiler"}
    run(w, now(), 10)
    assert (w.decisions["room"].state, w.decisions["boiler"].state) == ("would_run", "runs")
    w.debt = 30  # what the room would have taken is not missing from the battery
    run(w, now(level=85, battery=1000, house=2400), 300, 10, drawn={"boiler": 2000})
    assert w.decisions["boiler"].state == "runs"


def test_letting_it_control_starts_anew():
    w = watcher(Heater("boiler", 2000))
    run(w, now(), 10)
    assert w.running("boiler")
    w.controlled = {"boiler"}
    run(w, now(level=40, sun=0, battery=-400), 10, 10)
    assert not w.running("boiler")


def test_hidden_sun_gets_two_minutes_to_show_itself():
    def tried(after):
        w = watcher(Heater("boiler", 2000))
        w.controlled = {"boiler"}
        run(w, now(level=97, sun=400, battery=0), 10)
        assert (w.decisions["boiler"].state, w.decisions["boiler"].reason) == ("runs", "full")
        run(w, now(level=97, sun=400, house=2400, battery=-2000), 100, 10, drawn={"boiler": 2000})
        assert w.running("boiler")
        run(w, after, 60, 120, drawn={"boiler": 2000})
        return w.running("boiler")

    assert tried(now(level=97, sun=2400, house=2400, battery=0))
    assert not tried(now(level=97, sun=400, house=2400, battery=-2000))


def test_a_hot_boiler_leaves_its_sun_to_the_next():
    w = watcher(Heater("boiler", 2000), Heater("room", 900))
    w.controlled = {"boiler", "room"}
    run(w, now(battery=2200), 0)
    run(w, now(house=2400, battery=200), 200, 10, drawn={"boiler": 2000})
    assert not w.running("room")
    run(w, now(battery=2200), 200, 220, drawn={"boiler": 0})
    assert w.running("boiler")
    assert w.running("room")


def test_what_the_person_wants_waits_for_neither_sun_nor_hours():
    w = watcher(Heater("boiler", 2000, hours=(time(1), time(2))))
    w.controlled = w.forced = {"boiler"}
    run(w, now(level=50, sun=0, battery=-400), 300)
    assert w.decisions["boiler"].reason == "now"
    run(w, now(level=30, sun=0, house=2400, battery=-2400), 10, 300)
    assert (w.running("boiler"), w.decisions["boiler"].reason) == (False, "ups")


@pytest.mark.parametrize("seed", range(6))
def test_whole_days_never_take_the_battery_under_the_ups_level(seed):
    """Two heaters that are really switched, in a house whose clouds and kettle come by chance."""
    chance = Random(seed)
    w = watcher(Heater("boiler", 2000), Heater("room", 900, climate=True))
    w.controlled = {"boiler", "room"}
    level, changes, before, cloud, kettle = chance.uniform(31, 90), 0, set(), 1.0, 0
    for s in range(0, 2 * 86400, 10):
        hour = s / 3600 % 24
        if s % 600 == 0:
            cloud, kettle = chance.uniform(0.05, 1), chance.choice((0, 0, 0, 2000))
            w.planned = chance.choice((None, 20, 45, 60))
        on = {k for k in w.controlled if w.running(k)}
        changes += len(on ^ before)
        assert not on or level > 30 - 0.1
        before = on
        drawn = {"boiler": 2000 * ("boiler" in on), "room": 900 * ("room" in on)}
        house = 300 + kettle + sum(drawn.values())
        sun = max(0, 5000 * math.sin((hour - 6) / 12 * math.pi)) * cloud if 6 < hour < 18 else 0
        battery = sun - house
        if level >= 100 and battery > 0:  # full: the inverter takes only what is used
            sun, battery = house, 0
        level = min(100, max(0, level) + battery * 10 / 3.6e6 / 10 * 100)
        r = Readings(solar=sun, house=house, battery=battery, grid=0.0, level=round(level, 1))
        w.step(s, time(int(hour), int(hour % 1 * 60)), s // 86400, r, drawn)
    assert 2 <= changes < 150

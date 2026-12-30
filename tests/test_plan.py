"""The averages that are sent and the plan that comes back, without Home Assistant."""

from datetime import UTC, datetime, timedelta

import pytest

from custom_components.creavision.plan import BadPlan, Plan, accept
from custom_components.creavision.quarters import KEPT, Quarters
from custom_components.creavision.rules import House, Readings, Watcher

NOON = datetime(2030, 1, 10, 12, 0, tzinfo=UTC)
FOR = (10.0, 30.0, 80.0)


def raw(**changes):
    made_for = {"battery_kwh": 10, "ups_pct": 30, "cautious_pct": 80}
    plan = {"made_at": "2030-01-10T12:00:05Z", "made_for": made_for, "from": "2030-01-10T12:00:00Z"}
    return {**plan, "keep_pct": [20, 10, -30], "sun_wh": [2000, 1500, 0], **changes}


def fill(q, start, minutes, values=None, hidden=False, drawn=None, step=10):
    done = False
    for i in range(0, minutes * 60, step):
        at = start + timedelta(seconds=i)
        done |= q.add(at, step, values or {"sun_w": 1000}, hidden, drawn or {}, {"a": 1500})
    return done


def test_a_quarter_is_averaged_when_the_next_begins():
    q = Quarters()
    assert not fill(q, NOON, 10, {"sun_w": 900, "grid_w": -300.0}, True, {"a": 1500})
    assert not fill(q, NOON + timedelta(minutes=10), 5, {"sun_w": 1200, "grid_w": None}, drawn={"a": 3})
    assert fill(q, NOON + timedelta(minutes=15), 1)
    assert q.done == [
        {
            "start": "2030-01-10T12:00:00+00:00",
            "sun_w": 1000.0,
            "grid_w": -300.0,
            "sun_hidden_min": 10.0,
            "devices": [{"id": "a", "on_min": 10.0, "energy_wh": 250.0}],
        }
    ]


def test_a_value_missing_for_more_than_five_minutes_is_left_out():
    q = Quarters()
    fill(q, NOON, 9, {"sun_w": 900, "house_w": 200})
    fill(q, NOON + timedelta(minutes=9), 6, {"sun_w": None, "house_w": 200})
    fill(q, NOON + timedelta(minutes=15), 1)
    assert q.done == [{"start": "2030-01-10T12:00:00+00:00", "house_w": 200.0}]


def test_a_broken_sensor_is_left_out():
    q = Quarters()
    fill(q, NOON, 15, {"sun_w": 1e9, "house_w": 200}, drawn={"a": 1e9})
    fill(q, NOON + timedelta(minutes=15), 1)
    assert q.done == [{"start": "2030-01-10T12:00:00+00:00", "house_w": 200.0}]


def test_a_clock_set_back_brings_no_quarter_twice():
    q = Quarters()
    fill(q, NOON, 31)
    fill(q, NOON, 16)
    starts = [r["start"][11:16] for r in q.done]
    assert starts == ["12:00", "12:15"]


def test_seven_days_are_kept_and_what_is_stored_is_forgotten():
    q = Quarters([{"start": (NOON + timedelta(minutes=15 * i)).isoformat()} for i in range(KEPT + 5)])
    assert len(q.done) == KEPT
    q.forget(NOON + timedelta(minutes=15 * (KEPT + 3)))
    assert [r["start"] for r in q.done] == [
        (NOON + timedelta(minutes=15 * i)).isoformat() for i in (KEPT + 3, KEPT + 4)
    ]


def test_the_level_lies_on_a_line_between_the_hours_and_ends_with_the_plan():
    plan = Plan.read(raw())
    at = [plan.level(NOON + timedelta(minutes=m)) for m in (-1, 0, 30, 60, 90, 120, 121)]
    assert at == [None, 20, 15, 10, -10, -30, None]


@pytest.mark.parametrize(
    "changes",
    [
        {"keep_pct": [20, None, 10]},
        {"keep_pct": [20, 101, 10]},
        {"keep_pct": [20, float("nan"), 10]},
        {"keep_pct": [20, True, 10]},
        {"keep_pct": [20, 10]},
        {"keep_pct": [], "sun_wh": []},
        {"keep_pct": [0] * 241, "sun_wh": [0] * 241},
        {"sun_wh": [1, 2, -1]},
        {"from": "2030-01-10T12:30:00Z"},
        {"from": "2030-01-10T12:00:00"},
        {"made_at": None},
        {"made_at": "2030-13-01T00:00:00Z"},
        {"made_for": None},
        {"made_for": {"battery_kwh": 10, "ups_pct": 30, "cautious_pct": 70}},
    ],
)
def test_a_bad_plan_is_not_used(changes):
    with pytest.raises(BadPlan):
        accept(raw(**changes), FOR, None)


def test_an_older_plan_does_not_replace_a_newer_one():
    old = accept(raw(), FOR, None)
    assert accept(raw(), FOR, old).keep == old.keep
    with pytest.raises(BadPlan):
        accept(raw(made_at="2030-01-10T11:00:00Z"), FOR, old)
    for wrong in (None, [], "plan", {}):
        with pytest.raises(BadPlan):
            accept(wrong, FOR, old)


def test_the_rules_follow_the_plan_but_never_under_the_ups_level():
    w = Watcher(House(10, 30, 80, 5000), [])
    w.step(0, NOON.time(), 1, Readings(2000, 300, 1700, 0, 60), {})
    assert (w.keep, w.floor, w.spare_kwh) == (80, 80, 0)
    w.planned = 45.0
    assert (w.keep, w.floor, w.spare_kwh) == (45, 45, 1.5)
    w.planned = -30.0
    assert (w.keep, w.floor, w.spare_kwh) == (-30, 30, 3)

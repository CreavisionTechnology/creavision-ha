"""Control: what is switched, what is left alone, and what happens when Home Assistant stops."""

from datetime import timedelta

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from .conftest import show as show_all
from .conftest import start, value
from .test_account import ACCOUNT, CALL, answer

BOILER, ROOM = "switch.example_boiler", "climate.example_room"


class Home:
    """A made-up house whose devices do what they are told."""

    def __init__(self, hass):
        self.hass, self.orders, self.deaf = hass, [], set()
        self.plug("off")
        self.room("off", 20)

    def serve(self):
        """Take the orders. Only after the start: it brings Home Assistant's own services."""
        for domain, service in (
            ("switch", "turn_on"), ("switch", "turn_off"), ("climate", "set_hvac_mode"),
            ("climate", "set_temperature"), ("button", "press"),
        ):  # fmt: skip
            self.hass.services.async_register(domain, service, self.take)

    def plug(self, state):
        self.hass.states.async_set(BOILER, state)

    def room(self, mode, target):
        self.hass.states.async_set(ROOM, mode, {"temperature": target, "current_temperature": 20.5})

    async def take(self, call):
        entity = call.data["entity_id"]
        entity = entity if isinstance(entity, str) else entity[0]
        if not entity.startswith("button.solar"):
            self.orders.append(
                (call.service, entity.split(".")[0], call.data.get("temperature", call.data.get("hvac_mode")))
            )
        if entity in self.deaf:
            return
        if entity == BOILER or call.service == "press":
            self.plug("off" if call.service == "turn_off" else "on")
            return
        old = self.hass.states.get(ROOM)
        self.room(call.data.get("hvac_mode", old.state), call.data.get("temperature", old.attributes["temperature"]))

    @property
    def now(self):
        room = self.hass.states.get(ROOM)
        return self.hass.states.get(BOILER).state, room.state, room.attributes["temperature"]


def sun(hass, **readings):
    """The readings, without touching the devices."""
    kept = [hass.states.get(e) for e in (BOILER, ROOM)]
    show_all(hass, **readings)
    for state in kept:
        hass.states.async_set(state.entity_id, state.state, state.attributes)


SUNNY = {"sun": 3400, "house": 400, "battery": 3000, "level": 90}
DARK = {"sun": 0, "house": 400, "battery": -400, "level": 35}


@pytest.fixture
def paid(options):
    options["devices"][0]["stays_on_understood"] = True
    return MockConfigEntry(domain="creavision", title="Solar", data=dict(ACCOUNT), options=options, entry_id="example")


@pytest.fixture
def server(aioclient_mock):
    return aioclient_mock


@pytest.fixture
async def home(hass, ready, clock, paid, server):
    """The house with the solar plan, still with nothing allowed."""
    home = Home(hass)
    sun(hass, **SUNNY)
    server.post(CALL, json=answer(paid_until=(dt_util.utcnow() + timedelta(days=30)).isoformat()))
    await start(hass, paid)
    home.serve()
    await clock.go(20)
    return home


async def allow(hass, paid, *keys):
    for key in keys:
        await paid.runtime_data.control.async_allow(key)
    await hass.async_block_till_done()


def decision(hass, entry, key="aaaa"):
    state = value(hass, entry, f"device_{key}_wish")
    return state.state, state.attributes["reason"]


async def test_nothing_is_switched_until_it_is_allowed(hass, home, clock, paid):
    assert value(hass, paid, "device_aaaa_may", "switch").state == "off"
    assert value(hass, paid, "device_aaaa_run", "button").state == "unavailable"
    await clock.go(600)
    assert decision(hass, paid) == ("would_run", "spare")
    assert home.orders == []


async def test_it_switches_on_with_sun_and_off_at_the_level_to_keep(hass, home, clock, paid):
    await allow(hass, paid, "aaaa", "bbbb")
    await clock.go(20)
    assert home.now[:2] == ("on", "off")  # one change, then two minutes
    await clock.go(130)
    assert home.now == ("on", "heat", 23)
    assert decision(hass, paid) == ("runs", "spare")
    await clock.go(700)
    sun(hass, **{**DARK, "level": 39})
    await clock.go(60)
    assert home.now == ("off", "off", 20)
    assert home.orders == [
        ("turn_on", "switch", None), ("set_hvac_mode", "climate", "heat"), ("set_temperature", "climate", 23),
        ("set_temperature", "climate", 20), ("set_hvac_mode", "climate", "off"), ("turn_off", "switch", None),
    ]  # fmt: skip


async def test_a_plug_that_was_on_waits_for_the_sun_and_is_given_back_on(hass, home, clock, paid):
    sun(hass, **DARK)
    home.plug("on")
    await clock.go(20)
    await allow(hass, paid, "aaaa")
    await clock.go(20)
    assert home.now[0] == "off"
    await paid.runtime_data.control.async_forbid("aaaa")
    await clock.go(60)
    assert home.now[0] == "on"
    assert value(hass, paid, "device_aaaa_may", "switch").state == "off"


async def test_a_climate_device_gets_its_own_target_back(hass, home, clock, paid):
    home.room("heat", 19)
    await clock.go(20)
    await allow(hass, paid, "bbbb")
    await clock.go(60)
    assert home.now[1:] == ("heat", 23)
    await paid.runtime_data.control.async_forbid("bbbb")
    await hass.async_block_till_done()
    assert home.now[1:] == ("heat", 19)
    await clock.go(40)
    # a higher target of the person's own is not taken down
    home.room("heat", 25)
    await allow(hass, paid, "bbbb")
    await clock.go(200)
    assert home.now[1:] == ("heat", 25)


async def test_a_change_by_hand_is_left_alone_until_tomorrow(hass, home, clock, paid, freezer):
    await allow(hass, paid, "aaaa", "bbbb")
    await clock.go(300)
    home.orders.clear()
    home.plug("off")
    home.room("heat", 21)
    await clock.go(1200)
    assert (home.now, home.orders) == (("off", "heat", 21), [])
    assert decision(hass, paid) == ("off", "hand")
    assert value(hass, paid, "device_aaaa_wish").attributes["paused"]
    # resume, or the next day
    await paid.runtime_data.control.async_resume("aaaa")
    await clock.go(20)
    assert home.now[0] == "on"
    freezer.move_to(dt_util.start_of_local_day() + timedelta(days=1, minutes=1))
    await clock.go(150)
    assert home.now[1:] == ("heat", 23)


async def test_a_plug_that_was_switched_on_by_hand_stays_on(hass, home, clock, paid):
    sun(hass, **DARK)
    await allow(hass, paid, "aaaa")
    await clock.go(60)
    home.plug("on")
    await clock.go(600)
    assert home.now[0] == "on"
    assert home.orders == []


async def test_a_plug_that_comes_back_from_a_power_cut_is_put_right(hass, home, clock, paid):
    await allow(hass, paid, "aaaa")
    await clock.go(20)
    home.plug("unavailable")
    await clock.go(30)
    home.plug("off")  # as it starts
    await clock.go(20)
    assert home.now[0] == "on"
    home.plug("unavailable")
    await clock.go(150)
    assert decision(hass, paid) == ("off", "silent")
    home.plug("on")
    await clock.go(20)
    assert home.now[0] == "off"


async def test_run_for_an_hour_and_stop_until_tomorrow(hass, home, clock, paid):
    sun(hass, **{**DARK, "level": 60})
    await allow(hass, paid, "aaaa")

    async def button(what):
        entity = value(hass, paid, f"device_aaaa_{what}", "button").entity_id
        await hass.data["entity_components"]["button"].get_entity(entity).async_press()
        await hass.async_block_till_done()

    await button("run")
    assert home.now[0] == "on"
    await clock.go(3500)
    assert home.now[0] == "on"
    assert decision(hass, paid) == ("runs", "now")
    await clock.go(150)
    assert home.now[0] == "off"
    await button("run")
    await button("stop")
    assert home.now[0] == "off"
    sun(hass, **SUNNY)
    await clock.go(1200)
    assert (home.now[0], decision(hass, paid)) == ("off", ("off", "stopped"))


async def test_run_now_never_goes_under_the_ups_level(hass, home, clock, paid):
    sun(hass, **{**DARK, "level": 33})
    await allow(hass, paid, "aaaa")
    await paid.runtime_data.control.async_run("aaaa")
    await clock.go(20)
    assert home.now[0] == "on"
    sun(hass, **{**DARK, "level": 30})
    await clock.go(20)
    assert (home.now[0], decision(hass, paid)) == ("off", ("off", "ups"))
    sun(hass, **{**DARK, "level": 34})
    await clock.go(60)
    assert home.now[0] == "off"


async def test_a_missing_reading_switches_all_off(hass, home, clock, paid):
    await allow(hass, paid, "aaaa", "bbbb")
    await clock.go(900)
    hass.states.async_set("sensor.example_house", "unavailable")
    await clock.go(140)
    assert home.now == ("off", "off", 20)


async def test_shutdown_switches_off_first(hass, home, clock, paid, hass_storage):
    home.room("heat", 19)
    await clock.go(20)
    await allow(hass, paid, "aaaa", "bbbb")
    await clock.go(300)
    assert home.now == ("on", "heat", 23)
    for job in list(hass._shutdown_jobs):
        await hass.async_run_hass_job(job.job, *job.args)
    assert home.now == ("off", "heat", 19)
    await clock.go(600)
    assert home.now == ("off", "heat", 19)
    kept = hass_storage["creavision.example.control"]["data"]["devices"]
    assert all(d["may"] and d["on"] for d in kept.values())  # the next start looks whether they followed


async def test_after_a_crash_everything_is_put_right(hass, ready, clock, paid, server, hass_storage):
    """The devices are still as the last order left them, and the sun has gone."""
    home = Home(hass)
    sun(hass, **DARK)
    home.plug("unavailable")  # comes a little later than Home Assistant
    home.room("heat", 23)
    until = (dt_util.utcnow() + timedelta(days=10)).isoformat()
    both = {"may": True, "taken": True, "on": True}
    hass_storage["creavision.example"] = {"version": 1, "data": {"paid_until": until}}
    hass_storage["creavision.example.control"] = {
        "version": 1,
        "data": {
            "devices": {"aaaa": {"entity": BOILER, **both}, "bbbb": {"entity": ROOM, **both, "before": ["off", 18]}}
        },
    }
    server.post(CALL, status=503)
    await start(hass, paid)
    home.serve()
    await clock.go(80)
    assert home.now[1:] == ("off", 18)
    home.plug("on")
    await clock.go(20)
    assert home.now[0] == "off"


async def test_reloading_switches_off_and_goes_on(hass, home, clock, paid):
    await allow(hass, paid, "aaaa")
    await clock.go(20)
    assert await hass.config_entries.async_unload(paid.entry_id)
    assert home.now[0] == "off"
    assert await hass.config_entries.async_setup(paid.entry_id)
    home.serve()
    await clock.go(20)
    assert home.now[0] == "on"


async def test_removing_gives_the_devices_back(hass, ready, clock, home, paid, server):
    server.delete(f"{ACCOUNT['address']}/connect/v1/connection", status=204)
    sun(hass, **DARK)
    home.plug("on")
    await clock.go(20)
    await allow(hass, paid, "aaaa")
    await clock.go(20)
    assert home.now[0] == "off"
    await hass.config_entries.async_remove(paid.entry_id)
    await hass.async_block_till_done()
    assert home.now[0] == "on"


async def test_a_device_that_is_no_longer_picked_is_given_back(hass, home, clock, paid):
    sun(hass, **DARK)
    home.plug("on")
    await clock.go(20)
    await allow(hass, paid, "aaaa")
    await clock.go(20)
    assert home.now[0] == "off"
    options = {**paid.options, "devices": [paid.options["devices"][1]]}
    hass.config_entries.async_update_entry(paid, options=options)
    await hass.config_entries.async_reload(paid.entry_id)
    home.serve()
    await clock.go(20)
    assert home.now[0] == "on"
    assert not er.async_get(hass).async_get_entity_id("switch", "creavision", "example_device_aaaa_may")


async def test_the_end_of_the_plan_works_without_internet(hass, home, clock, paid, server, freezer):
    await allow(hass, paid, "aaaa", "bbbb")
    await clock.go(200)
    assert home.now == ("on", "heat", 23)
    server.clear_requests()
    server.post(CALL, status=503)
    issues = ir.async_get(hass)
    assert not issues.async_get_issue("creavision", "plan_ends")
    freezer.tick(timedelta(days=24))
    await clock.go(20)
    assert issues.async_get_issue("creavision", "plan_ends")
    freezer.tick(timedelta(days=6))
    await clock.go(60)
    assert home.now == ("off", "off", 20)
    assert not issues.async_get_issue("creavision", "plan_ends")
    assert issues.async_get_issue("creavision", "plan_ended")
    assert value(hass, paid, "device_aaaa_may", "switch").state == "on"
    assert decision(hass, paid)[0] != "runs"
    with pytest.raises(HomeAssistantError):
        await paid.runtime_data.control.async_run("aaaa")
    # paid again: it goes on by itself
    server.clear_requests()
    server.post(CALL, json=answer(paid_until=(dt_util.utcnow() + timedelta(days=30)).isoformat()))
    await clock.go(11000)
    assert home.now[0] == "on"
    assert not issues.async_get_issue("creavision", "plan_ended")


async def test_an_answer_without_a_date_ends_control(hass, home, clock, paid, server):
    await allow(hass, paid, "aaaa")
    await clock.go(20)
    server.clear_requests()
    server.post(CALL, json=answer())
    await clock.go(11000)
    assert home.now[0] == "off"
    assert not paid.runtime_data.link.may_control


async def test_what_must_be_so_before_it_may_control(hass, ready, clock, entry, paid, server, options):
    home = Home(hass)
    sun(hass, **SUNNY)
    await start(hass, entry)
    with pytest.raises(HomeAssistantError) as no:
        await entry.runtime_data.control.async_allow("bbbb")
    assert no.value.translation_key == "no_control"
    assert await hass.config_entries.async_remove(entry.entry_id)

    server.post(CALL, json=answer(paid_until=(dt_util.utcnow() + timedelta(days=30)).isoformat()))
    options["devices"][0].pop("stays_on_understood")
    options["devices"][1]["other_control"] = "input_boolean.example_other"
    hass.states.async_set("input_boolean.example_other", "on")
    other = MockConfigEntry(domain="creavision", data=dict(ACCOUNT), options=options, entry_id="example2")
    await start(hass, other)
    home.serve()
    await clock.go(20)
    for key, why in (("aaaa", "stays_on"), ("bbbb", "other_controls")):
        with pytest.raises(HomeAssistantError) as no:
            await other.runtime_data.control.async_allow(key)
        assert no.value.translation_key == why
    hass.states.async_set("input_boolean.example_other", "off")
    await allow(hass, other, "bbbb")
    await clock.go(60)
    assert home.now[1:] == ("heat", 23)
    hass.states.async_set("input_boolean.example_other", "on")
    await clock.go(60)
    assert home.now[1:] == ("off", 20)


async def test_a_plug_with_an_off_timer_is_pressed_every_two_minutes(hass, ready, clock, options, server):
    maker = MockConfigEntry(domain="example")
    maker.add_to_hass(hass)
    plug = dr.async_get(hass).async_get_or_create(config_entry_id=maker.entry_id, identifiers={("example", "plug")})
    registry = er.async_get(hass)
    registry.async_get_or_create("switch", "example", "1", suggested_object_id="example_boiler", device_id=plug.id)
    registry.async_get_or_create(
        "button",
        "example",
        "2",
        suggested_object_id="example_five",
        device_id=plug.id,
        original_name="On for 5 minutes",
    )
    home = Home(hass)
    sun(hass, **SUNNY)
    server.post(CALL, json=answer(paid_until=(dt_util.utcnow() + timedelta(days=30)).isoformat()))
    entry = MockConfigEntry(domain="creavision", data=dict(ACCOUNT), options=options, entry_id="example")
    await start(hass, entry)
    home.serve()
    await clock.go(20)
    await allow(hass, entry, "aaaa")
    await clock.go(600)
    presses = home.orders.count(("press", "button", None))
    assert presses in (5, 6)
    assert ("turn_on", "switch", None) not in home.orders
    sun(hass, **DARK)
    await clock.go(20)
    assert home.now[0] == "off"


async def test_a_device_that_does_not_follow_is_left_off(hass, home, clock, paid):
    home.deaf.add(BOILER)
    await allow(hass, paid, "aaaa")
    await clock.go(400)
    assert decision(hass, paid) == ("off", "silent")
    assert home.orders.count(("turn_on", "switch", None)) == 3


async def test_the_dashboard_learns_whether_the_history_is_paid(hass, home, clock, paid, hass_ws_client):
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "creavision/solar"})
    account = (await client.receive_json())["result"]["account"]
    assert account == {"connected": True, "no_plan": None, "paid": True, "ended": False}


async def test_an_order_that_got_lost_when_it_was_forbidden(hass, home, clock, paid):
    await allow(hass, paid, "aaaa")
    await clock.go(20)
    home.plug("unavailable")
    home.deaf.add(BOILER)
    await paid.runtime_data.control.async_forbid("aaaa")
    await clock.go(20)
    home.deaf.clear()
    home.plug("on")
    await clock.go(60)
    assert home.now[0] == "off"


async def test_an_order_that_got_lost_at_a_stop(hass, home, clock, paid):
    home.room("heat", 19)
    await clock.go(20)
    await allow(hass, paid, "bbbb")
    await clock.go(60)
    assert home.now[1:] == ("heat", 23)
    home.deaf.add(ROOM)
    assert await hass.config_entries.async_unload(paid.entry_id)
    home.deaf.clear()
    sun(hass, **DARK)
    assert await hass.config_entries.async_setup(paid.entry_id)
    home.serve()
    await clock.go(120)
    assert home.now[1:] == ("heat", 19)


async def test_an_order_that_failed_for_a_device_no_longer_picked(hass, home, clock, paid):
    async def fails(call):
        raise HomeAssistantError("no radio")

    await allow(hass, paid, "aaaa")
    await clock.go(20)
    hass.services.async_register("switch", "turn_off", fails)
    hass.config_entries.async_update_entry(paid, options={**paid.options, "devices": [paid.options["devices"][1]]})
    await hass.config_entries.async_reload(paid.entry_id)
    hass.services.async_register("switch", "turn_off", fails)
    await clock.go(20)
    assert home.now[0] == "on"
    home.serve()
    await clock.go(200)
    assert home.now[0] == "off"
    assert not paid.runtime_data.control.leaving


async def test_the_old_target_is_asked_for_until_it_is_there(hass, home, clock, paid):
    home.room("heat", 19)
    await clock.go(20)
    await allow(hass, paid, "bbbb")
    await clock.go(700)
    home.deaf.add(ROOM)
    sun(hass, **DARK)
    await clock.go(400)
    assert home.now[1:] == ("heat", 23)
    home.deaf.clear()
    await clock.go(120)
    assert home.now[1:] == ("heat", 19)


async def test_the_other_switch_comes_late_at_a_start(hass, ready, clock, options, server):
    options["devices"][0].update(stays_on_understood=True, other_control="input_boolean.example_other")
    hass.states.async_set("input_boolean.example_other", "off")
    entry = MockConfigEntry(domain="creavision", data=dict(ACCOUNT), options=options, entry_id="example")
    home = Home(hass)
    sun(hass, **DARK)
    home.plug("on")
    server.post(CALL, json=answer(paid_until=(dt_util.utcnow() + timedelta(days=30)).isoformat()))
    await start(hass, entry)
    home.serve()
    await clock.go(20)
    await allow(hass, entry, "aaaa")
    await clock.go(20)
    assert home.now[0] == "off"
    assert await hass.config_entries.async_unload(entry.entry_id)
    hass.states.async_remove("input_boolean.example_other")
    assert await hass.config_entries.async_setup(entry.entry_id)
    home.serve()
    await clock.go(20)
    hass.states.async_set("input_boolean.example_other", "off")
    await clock.go(20)
    await entry.runtime_data.control.async_forbid("aaaa")
    await clock.go(20)
    assert home.now[0] == "on"


async def test_numbers_that_no_longer_change_are_not_believed(hass, home, clock, paid):
    await allow(hass, paid, "aaaa")
    await clock.go(20)
    clock.reporting = False
    await clock.go(500)
    assert home.now[0] == "on"
    await clock.go(400)
    assert (home.now[0], decision(hass, paid)) == ("off", ("off", "missing"))


async def test_a_battery_percent_that_stands_still_is_counted_on(hass, home, clock, paid):
    """The other sensors still report, and the battery empties."""
    sun(hass, **{**DARK, "level": 60, "house": 2400, "battery": -2400})
    await clock.go(20)
    stands = hass.states.get("sensor.example_battery")
    clock.silent = {stands.entity_id}
    await clock.go(1200)
    hub = paid.runtime_data
    assert "battery_level" in hub.missing
    assert hub.watcher.level < 60


@pytest.mark.parametrize("after", [0, 40])
@pytest.mark.parametrize("forbidden", [False, True])
async def test_off_that_is_shown_and_then_taken_back(hass, home, clock, paid, forbidden, after):
    """The order got lost, but the other integration showed off until it asked the device."""
    await allow(hass, paid, "aaaa")
    await clock.go(700)
    if forbidden:
        await paid.runtime_data.control.async_forbid("aaaa")
        await hass.async_block_till_done()
    else:
        sun(hass, **{**DARK, "level": 39})
        await clock.go(10)
    await clock.go(after)
    assert home.now[0] == "off"
    home.plug("on")
    await clock.go(120)
    assert home.now[0] == "off"
    home.plug("on")  # later it is a hand
    await clock.go(60)
    assert home.now[0] == "on"


async def test_an_old_target_that_is_shown_and_then_taken_back(hass, home, clock, paid):
    home.room("heat", 19)
    await clock.go(20)
    await allow(hass, paid, "bbbb")
    await clock.go(700)
    sun(hass, **DARK)
    await clock.go(10)
    assert home.now[1:] == ("heat", 19)
    home.room("heat", 23)
    await clock.go(120)
    assert home.now[1:] == ("heat", 19)


async def test_a_full_battery_percent_that_stands_still_is_not_believed(hass, home, clock, paid):
    sun(hass, **{**SUNNY, "level": 100})
    await allow(hass, paid, "aaaa")
    clock.silent = {"sensor.example_battery"}
    await clock.go(7200)
    assert home.now[0] == "on"  # nothing goes in any more, and that is as it should be
    assert not paid.runtime_data.missing
    sun(hass, **{**DARK, "level": 100, "house": 2400, "battery": -2400})
    await clock.go(4 * 3600)
    assert home.now[0] == "off"

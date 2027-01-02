"""Live values: only with the person's yes, only while the server wants them, and never twice."""

from http import HTTPStatus
from itertools import pairwise

from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.creavision.live import averages, pace

from .conftest import show, start
from .test_account import ACCOUNT, ALLOWED, CALL, SERVER, answer, connect

LIVE = f"{SERVER}/connect/v1/live"


def home(options, **more):
    return MockConfigEntry(
        domain="creavision", title="Solar", data=dict(ACCOUNT), options={**options, **more}, entry_id="example"
    )


@pytest.fixture
def server(aioclient_mock):
    return aioclient_mock


def serve(server, every=60, status=200, body=None, headers=None, **call):
    """Answer the calls with `every` in them (None: an older server), and the live values as asked."""
    server.clear_requests()
    server.post(CALL, json={**answer(**call), **({} if every is None else {"live_every_s": every})})
    server.post(LIVE, status=status, json=body or {"live_every_s": every or 60}, headers=headers or {})


def sent(server):
    return [body for _, url, body, _ in server.mock_calls if str(url) == LIVE]


def asked(hass):
    return ir.async_get(hass).async_get_issue("creavision", "live_values")


async def test_every_minute_the_averages_of_that_minute(hass, ready, clock, options, server):
    show(hass, sun=3000, house=400, battery=2600, level=60, boiler="on")
    serve(server)
    await start(hass, home(options, live_values=True))
    await clock.go(600)
    assert 8 <= len(sent(server)) <= 10
    assert sent(server)[-1] == {
        "program": "home-assistant",
        "version": "0.5.0",
        "solar": {
            "battery_pct": 60, "sun_w": 3000, "house_w": 400, "battery_w": 2600, "grid_w": 0, "keep_pct": 40,
            "devices": [{"id": "aaaa", "power_w": 1500}],
        },
    }  # fmt: skip
    (*_, headers) = server.mock_calls[-1]
    assert headers["Authorization"] == f"Bearer {ACCOUNT['account_key']}"
    assert asked(hass) is None

    # what happened before the last minute is not in it
    show(hass, sun=1000, house=400, battery=600, level=60)
    await clock.go(130)
    assert sent(server)[-1]["solar"]["sun_w"] == 1000
    assert "devices" not in sent(server)[-1]["solar"]


async def test_an_older_server_gets_none(hass, ready, clock, options, server):
    show(hass)
    serve(server, every=None)
    await start(hass, home(options, live_values=True))
    await clock.go(600)
    assert server.call_count and not sent(server)


async def test_switched_off_sends_none_and_asks_nothing(hass, ready, clock, options, server):
    show(hass)
    serve(server)
    await start(hass, home(options, live_values=False))
    await clock.go(600)
    assert server.call_count and not sent(server)
    assert asked(hass) is None


@pytest.mark.parametrize("yes", [True, False])
async def test_a_home_connected_before_is_asked_once(hass, ready, clock, options, server, yes):
    show(hass)
    serve(server)
    entry = home(options)
    await start(hass, entry)
    await clock.go(300)
    assert not sent(server)
    assert asked(hass).is_fixable

    assert await async_setup_component(hass, "repairs", {})
    flow = hass.data["repairs"]["flow_manager"]
    step = await flow.async_init("creavision", data={"issue_id": "live_values"})
    assert step["data_schema"]({}) == {"live_values": False}
    step = await flow.async_configure(step["flow_id"], {"live_values": yes})
    assert step["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options == {**options, "live_values": yes}
    assert asked(hass) is None
    await clock.go(300)
    assert bool(sent(server)) is yes
    await hass.config_entries.async_reload(entry.entry_id)
    await clock.go(60)
    assert asked(hass) is None


async def test_the_server_stops_them_until_it_asks_again(hass, ready, clock, options, server):
    show(hass)
    serve(server, body={"live_every_s": 0}, every=60)
    await start(hass, home(options, live_values=True))
    await clock.go(600)
    assert len(sent(server)) == 1
    serve(server)
    await clock.go(10800)
    before = len(sent(server))
    await clock.go(300)
    assert len(sent(server)) - before in (4, 5)


async def test_no_answer_waits_1_2_5_and_15_minutes_and_sends_nothing_twice(hass, ready, clock, options, server):
    show(hass)
    serve(server)
    times = []

    async def silent(method, url, data):
        times.append(clock.seconds)
        raise TimeoutError

    server.clear_requests()
    server.post(CALL, json={**answer(), "live_every_s": 60})
    server.post(LIVE, side_effect=silent)
    await start(hass, home(options, live_values=True))
    await clock.go(3600)
    waits = [b - a for a, b in pairwise(times)]
    assert [round(w / 60) for w in waits[:5]] == [1, 2, 5, 15, 15]
    # back again: one minute's values, not the ones that were missed
    serve(server)
    await clock.go(1200)
    assert len(sent(server)) > 1


@pytest.mark.parametrize(
    ("status", "code", "wait", "most"),
    [
        (HTTPStatus.UNAUTHORIZED, "connection_ended", None, 1),
        (HTTPStatus.UPGRADE_REQUIRED, "too_old", None, 1),
        (HTTPStatus.TOO_MANY_REQUESTS, "slow_down", "600", 2),
        (HTTPStatus.SERVICE_UNAVAILABLE, "try_later", "600", 2),
        (HTTPStatus.BAD_GATEWAY, "unknown", None, 4),
        (HTTPStatus.BAD_REQUEST, "bad_call", None, 15),
    ],
)
async def test_refusals(hass, ready, clock, options, server, status, code, wait, most):
    show(hass)
    headers = {"Retry-After": wait} if wait else {}
    serve(server, status=status, body={"title": "x", "status": status, "code": code}, headers=headers)
    entry = home(options, live_values=True)
    await start(hass, entry)
    await clock.go(900)
    assert most - 1 <= len(sent(server)) <= most and sent(server)
    assert entry.data == ACCOUNT  # only an answer to a call ends the connection


async def test_none_while_a_needed_reading_is_missing(hass, ready, clock, options, server):
    show(hass)
    serve(server)
    await start(hass, home(options, live_values=True))
    await clock.go(300)
    hass.states.async_set("sensor.example_house", "unavailable")
    await clock.go(200)
    before = len(sent(server))
    await clock.go(600)
    assert len(sent(server)) == before
    show(hass)
    await clock.go(300)
    assert len(sent(server)) > before


async def test_they_go_on_after_a_restart(hass, ready, clock, options, server):
    show(hass)
    serve(server)
    entry = home(options, live_values=True)
    await start(hass, entry)
    await clock.go(300)
    await hass.config_entries.async_reload(entry.entry_id)
    server.clear_requests()
    server.post(LIVE, json={"live_every_s": 60})
    await clock.go(200)
    assert len(sent(server)) >= 2


async def test_the_switch_under_configure(hass, ready, clock, options, server):
    show(hass)
    serve(server)
    entry = home(options, live_values=True)
    await start(hass, entry)
    await clock.go(300)
    flow = hass.config_entries.options
    step = await flow.async_init(entry.entry_id)
    assert "live" in step["menu_options"]
    step = await flow.async_configure(step["flow_id"], {"next_step_id": "live"})
    step = await flow.async_configure(step["flow_id"], {"live_values": False})
    await hass.async_block_till_done()
    assert entry.options == {**options, "live_values": False}
    before = len(sent(server))
    await clock.go(300)
    assert len(sent(server)) == before


@pytest.mark.parametrize(("data", "shown"), [({}, True), ({"ended": True, "address": SERVER}, False)])
async def test_the_switch_at_connecting(hass, ready, clock, options, server, data, shown):
    """On for a new connection, off for one that was there before the switch."""
    show(hass)
    entry = MockConfigEntry(domain="creavision", title="Solar", data=data, options=options, entry_id="example")
    await start(hass, entry)
    flow = hass.config_entries.options
    step = await flow.async_init(entry.entry_id)
    step = await flow.async_configure(step["flow_id"], {"next_step_id": "connect"})
    assert step["data_schema"]({"more": {}})["live_values"] is shown
    _, step = await connect(hass, flow, step, server, ALLOWED)
    assert step["reason"] == "connected"
    assert entry.options["live_values"] is shown


async def test_connecting_again_keeps_the_choice(hass, ready, clock, options, server):
    show(hass)
    entry = MockConfigEntry(
        domain="creavision", title="Solar", data={"ended": True, "address": SERVER}, options=options, entry_id="example"
    )
    await start(hass, entry)
    flow = hass.config_entries.flow
    (step,) = flow.async_progress()
    _, step = await connect(hass, flow, step, server, ALLOWED)
    assert step["reason"] == "reauth_successful"
    assert entry.options["live_values"] is False


def test_the_pace_has_limits():
    assert [pace(x) for x in (60, 1, 30, 3600)] == [60, 30, 30, 3600]
    assert [pace(x) for x in (None, 0, -5, 3601, True, "60", 60.5)] == [None] * 7


def test_averages_leave_out_what_is_not_there():
    one = {"battery_pct": 50, "sun_w": 1000, "grid_w": None}
    two = {"battery_pct": 51, "sun_w": 4000, "grid_w": 100}
    assert averages([(20, one, {"a": 0, "b": 5}), (10, two, {"a": 1500, "b": 5})], {"a": 1500, "b": 900}) == {
        "battery_pct": 50.3,
        "sun_w": 2000,
        "devices": [{"id": "a", "power_w": 500}],
    }

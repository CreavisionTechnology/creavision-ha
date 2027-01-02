"""The account: connecting, calling, and going on when the server does not answer."""

import asyncio
from datetime import timedelta
from http import HTTPStatus
import json
from unittest.mock import patch

from aiohttp import (
    ClientConnectorCertificateError,
    ClientConnectorDNSError,
    ClientConnectorError,
    ServerDisconnectedError,
)
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.creavision.client import Refused, is_ours
from custom_components.creavision.link import place

from .conftest import show, start, value

SERVER = "https://connect.iot.creavision.tech"
CALL = f"{SERVER}/connect/v1/call"
CONNECTION = f"{SERVER}/connect/v1/connection"
ACCOUNT = {"account_key": "cvh_made-up-example-key", "address": SERVER}
WAITING = {
    "state": "waiting", "request": "cvr_made-up-example-request", "code": "BCDF-GHJK",
    "link": "https://iot.creavision.tech/connect", "ends_at": "2030-01-10T12:10:00Z", "ask_again_s": 5,
}  # fmt: skip
ALLOWED = {"state": "allowed", "key": ACCOUNT["account_key"], "address": SERVER, "parts": ["solar"], "next_call_s": 0}


def answer(keep=(40, 40, 40, 40, 40, 40, 40), every=10800, until=None, **solar):
    now = dt_util.utcnow()
    plan = {
        "made_at": now.isoformat(),
        "made_for": {"battery_kwh": 10, "ups_pct": 30, "cautious_pct": 80},
        "from": now.replace(minute=0, second=0, microsecond=0).isoformat(),
        "keep_pct": list(keep),
        "sun_wh": [1000] * len(keep),
    }
    part = {"version": 1, "plan": plan, **({"stored_until": until.isoformat()} if until else {}), **solar}
    return {"time": now.isoformat(), "next_call_s": every, "parts": {"solar": part}}


def refusal(server, status, code, wait=None):
    server.clear_requests()
    headers = {"Retry-After": str(wait)} if wait else {}
    server.post(CALL, status=status, json={"title": "x", "status": status, "code": code}, headers=headers)


@pytest.fixture
def server(aioclient_mock):
    return aioclient_mock


@pytest.fixture
def connected(options):
    return MockConfigEntry(domain="creavision", title="Solar", data=dict(ACCOUNT), options=options, entry_id="example")


def bodies(server):
    return [call[2] for call in server.mock_calls]


async def test_without_an_account_nothing_is_sent(hass, ready, clock, entry, server):
    show(hass)
    await start(hass, entry)
    await clock.go(1800)
    assert server.call_count == 0
    assert value(hass, entry, "last_call").state == "unavailable"
    assert not entry.runtime_data.link.quarters.done


async def test_a_call_sends_the_settings_and_brings_the_plan(hass, ready, clock, connected, server):
    hass.config.latitude, hass.config.longitude = 45.0123, 24.9811
    show(hass, level=60, boiler="on")
    server.post(CALL, json=answer())
    await start(hass, connected)
    assert float(value(hass, connected, "keep_level").state) == 80
    await clock.go(10)
    (method, _, body, headers) = server.mock_calls[0]
    assert (method, headers["Authorization"]) == ("POST", f"Bearer {ACCOUNT['account_key']}")
    assert body["parts"]["solar"] == {
        "version": 1,
        "settings": {
            "battery_kwh": 10,
            "ups_pct": 30,
            "cautious_pct": 80,
            "inverter_w": 5000,
            "panels_kw": 5,
            "place": {"lat": 45.0, "lon": 25.0},
            "devices": [
                {"id": "aaaa", "kind": "plug", "power_w": 1500},
                {"id": "bbbb", "kind": "climate", "power_w": 900},
            ],
        },
        "readings": [],
    }
    await clock.go(10)
    assert float(value(hass, connected, "keep_level").state) == 40
    assert float(value(hass, connected, "spare_energy").state) == 2

    # the next call is when the server said, with the quarters since, and no names in it
    server.clear_requests()
    until = dt_util.utcnow().replace(minute=0, second=0, microsecond=0) + timedelta(hours=2, minutes=45)
    server.post(CALL, json=answer(until=until))
    await clock.go(10700)
    assert server.call_count == 0
    await clock.go(120)
    assert server.call_count == 1
    readings = bodies(server)[0]["parts"]["solar"]["readings"]
    assert len(readings) == 11 or len(readings) == 12
    assert readings[1] == {
        "start": "2030-01-10T12:15:00+00:00",
        "battery_pct": 60,
        "sun_w": 3400,
        "house_w": 400,
        "battery_w": 3000,
        "grid_w": 0,
        "keep_pct": 40,
        "devices": [{"id": "aaaa", "on_min": 15, "energy_wh": 375}],
    }
    # what is stored is forgotten; the quarter that ended in the second of the call may still wait
    assert [q["start"][11:16] for q in connected.runtime_data.link.quarters.done] == ["14:45"]
    text = json.dumps(bodies(server))
    for private in ("example", "Boiler", "Room", "sensor", "45.0123"):
        assert private not in text


async def test_no_answer_is_tried_again_after_5_15_and_60_minutes(hass, ready, clock, connected, server):
    show(hass)
    server.post(CALL, exc=TimeoutError())
    await start(hass, connected)
    seen = []
    for minute in range(100):
        before = server.call_count
        await clock.go(60)
        if server.call_count > before:
            seen.append(minute)
    assert seen == [0, 5, 20, 80]
    assert float(value(hass, connected, "keep_level").state) == 80
    assert len(connected.runtime_data.link.quarters.done) == 6


async def test_the_server_sets_the_pace(hass, ready, clock, connected, server):
    show(hass)
    refusal(server, HTTPStatus.TOO_MANY_REQUESTS, "slow_down", 1800)
    await start(hass, connected)
    await clock.go(1790)
    assert server.call_count == 1
    with pytest.raises(HomeAssistantError):
        await connected.runtime_data.link.async_update_now()
    assert server.call_count == 1
    await clock.go(30)
    assert server.call_count == 2


async def test_a_call_that_is_too_large_is_halved_and_a_bad_one_given_up(hass, ready, clock, connected, server):
    show(hass)
    server.post(CALL, exc=TimeoutError())
    await start(hass, connected)
    await clock.go(3600)
    link = connected.runtime_data.link
    assert len(link.quarters.done) == 3
    refusal(server, HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "too_large")
    with pytest.raises(HomeAssistantError):
        await link.async_update_now()
    server.clear_requests()
    server.post(CALL, json=answer(until=dt_util.utcnow() - timedelta(minutes=45)))
    await clock.go(70)
    sent = bodies(server)[0]["parts"]["solar"]["readings"]
    assert [r["start"][11:16] for r in sent] == ["12:00"]
    # the rest follows soon, not in 3 hours
    server.clear_requests()
    refusal(server, HTTPStatus.BAD_REQUEST, "bad_call")
    await clock.go(320)
    assert server.call_count == 1
    assert link.quarters.done[0]["start"][11:16] == "12:30"


async def test_an_ended_connection_asks_the_person_and_the_plan_goes_on(hass, ready, clock, connected, server):
    show(hass)
    server.post(CALL, json=answer(every=900))
    await start(hass, connected)
    await clock.go(20)
    refusal(server, HTTPStatus.UNAUTHORIZED, "connection_ended")
    await clock.go(1800)
    assert server.call_count == 1
    assert "account_key" not in connected.data
    assert float(value(hass, connected, "keep_level").state) == 40
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == "reauth"
    # also over a restart
    assert await hass.config_entries.async_reload(connected.entry_id)
    await clock.go(20)
    assert server.call_count == 1
    assert float(value(hass, connected, "keep_level").state) == 40


async def test_going_on_without_an_account_after_it_ended(hass, ready, clock, connected, server):
    show(hass)
    refusal(server, HTTPStatus.UNAUTHORIZED, "connection_ended")
    await start(hass, connected)
    await clock.go(20)
    flow = hass.config_entries.options
    step = await flow.async_init(connected.entry_id)
    assert step["menu_options"][-2:] == ["connect", "without"]
    step = await flow.async_configure(step["flow_id"], {"next_step_id": "without"})
    assert step["reason"] == "disconnected"
    await hass.async_block_till_done()
    assert dict(connected.data) == {}
    assert not hass.config_entries.flow.async_progress()
    assert await hass.config_entries.async_reload(connected.entry_id)
    await hass.async_block_till_done()
    assert not hass.config_entries.flow.async_progress()


@pytest.mark.parametrize("closed", [False, True])
async def test_a_late_refusal_does_not_touch_a_new_connection(hass, ready, clock, connected, server, closed):
    show(hass)
    server.post(CALL, json=answer())
    await start(hass, connected)
    await clock.go(80)
    link = connected.runtime_data.link
    new = {**ACCOUNT, "account_key": "cvh_another-made-up-key"}

    async def late(*_args):
        if closed:
            assert await hass.config_entries.async_unload(connected.entry_id)
        hass.config_entries.async_update_entry(connected, data=new)
        raise Refused(401, "connection_ended")

    with patch("custom_components.creavision.link.client.call", late), pytest.raises(HomeAssistantError):
        await link.async_update_now()
    assert dict(connected.data) == new
    assert not hass.config_entries.flow.async_progress()


async def test_an_error_here_does_not_stop_the_calls(hass, ready, clock, connected, server):
    show(hass)
    server.post(CALL, json=answer())
    with patch("custom_components.creavision.link.Link._take", side_effect=RuntimeError):
        await start(hass, connected)
        await clock.go(20)
        assert server.call_count == 1
    await clock.go(320)
    assert server.call_count == 2
    assert float(value(hass, connected, "keep_level").state) == 40


async def test_an_old_version_stops_calling_and_says_so(hass, ready, clock, connected, server):
    show(hass)
    refusal(server, HTTPStatus.UPGRADE_REQUIRED, "too_old")
    await start(hass, connected)
    await clock.go(7200)
    assert server.call_count == 1
    assert ir.async_get(hass).async_get_issue("creavision", "too_old")


async def test_a_restart_keeps_the_plan_the_quarters_and_the_time(hass, ready, clock, connected, server):
    show(hass)
    server.post(CALL, json=answer())
    await start(hass, connected)
    await clock.go(1900)
    assert await hass.config_entries.async_reload(connected.entry_id)
    await clock.go(600)
    assert server.call_count == 1
    assert float(value(hass, connected, "keep_level").state) == 40
    assert len(connected.runtime_data.link.quarters.done) == 2


async def test_a_changed_setting_is_sent_soon_and_ends_the_plan(hass, ready, clock, connected, server, options):
    show(hass)
    server.post(CALL, json=answer())
    await start(hass, connected)
    await clock.go(100)
    hass.config_entries.async_update_entry(connected, options={**options, "cautious_level": 70.0})
    assert await hass.config_entries.async_reload(connected.entry_id)
    await clock.go(20)
    assert float(value(hass, connected, "keep_level").state) == 70
    await clock.go(20)
    assert server.call_count == 2
    # the plan of this answer was made for the settings of before
    assert float(value(hass, connected, "keep_level").state) == 70


async def test_answers_that_make_no_sense_do_no_harm(hass, ready, clock, connected, server):
    show(hass)
    await start(hass, connected)
    link = connected.runtime_data.link
    odd = [
        {"parts": 5},
        {"next_call_s": -1, "parts": {"solar": []}},
        {"time": "2030-13-01T00:00:00Z", "parts": {"solar": {"stored_until": "2030-02-31T00:00:00Z"}}},
        {"next_call_s": "soon", "time": 7, "parts": {"solar": {"plan": "x", "stored_until": "yesterday"}}},
        {"address": "https://example.com", "update_to": "<b>", "parts": {"solar": {"problem": "not_allowed"}}},
    ]
    for body in odd:
        server.clear_requests()
        server.post(CALL, json=body)
        await clock.go(70)
        await link.async_update_now()
        assert link.next_call - dt_util.utcnow() == timedelta(hours=3)
    assert connected.data["address"] == SERVER
    assert link.plan is None


async def test_update_and_clock_are_said(hass, ready, clock, connected, server):
    show(hass)
    late = (dt_util.utcnow() + timedelta(minutes=30)).isoformat()
    server.post(CALL, json={**answer(), "time": late, "update_to": "0.3.0"})
    await start(hass, connected)
    await clock.go(20)
    issues = ir.async_get(hass)
    assert issues.async_get_issue("creavision", "update").translation_placeholders == {"version": "0.3.0"}
    assert issues.async_get_issue("creavision", "clock")


async def connect(hass, flow, step, server, *answers):
    """Go through the code, with the server's later answers."""
    server.clear_requests()
    replies = iter([WAITING, *answers])

    async def reply(method, url, data):
        from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMockResponse

        return AiohttpClientMockResponse(method, url, json=next(replies))

    server.post(CONNECTION, side_effect=reply)
    turn = asyncio.sleep
    with patch("custom_components.creavision.config_flow.sleep", lambda _seconds: turn(0)):
        step = await flow.async_configure(step["flow_id"], {"more": {"server": SERVER}})
        seen = step
        await hass.async_block_till_done()
        step = await flow.async_configure(step["flow_id"])
    return seen, step


async def test_connecting_from_the_settings(hass, ready, clock, entry, server):
    show(hass)
    await start(hass, entry)
    flow = hass.config_entries.options
    step = await flow.async_init(entry.entry_id)
    assert "connect" in step["menu_options"] and "disconnect" not in step["menu_options"]
    step = await flow.async_configure(step["flow_id"], {"next_step_id": "connect"})
    assert step["step_id"] == "connect"
    wrong = await flow.async_configure(step["flow_id"], {"more": {"server": "https://example.com"}})
    assert wrong["errors"] == {"base": "not_ours"}
    seen, step = await connect(hass, flow, step, server, WAITING, {"state": "refused"})
    assert seen["type"] is FlowResultType.SHOW_PROGRESS
    assert seen["description_placeholders"] == {"code": "BCDF-GHJK", "link": "https://iot.creavision.tech/connect"}
    assert step["errors"] == {"base": "refused"}
    _, step = await connect(hass, flow, step, server, ALLOWED)
    assert step["reason"] == "connected"
    assert dict(entry.data) == ACCOUNT
    first, second = bodies(server)
    assert "request" not in first and second["request"] == WAITING["request"]
    server.clear_requests()
    server.post(CALL, json=answer())
    await hass.async_block_till_done()
    await clock.go(20)
    assert server.call_count == 1

    # and disconnecting
    server.clear_requests()
    server.delete(CONNECTION, status=204)
    step = await flow.async_init(entry.entry_id)
    step = await flow.async_configure(step["flow_id"], {"next_step_id": "disconnect"})
    step = await flow.async_configure(step["flow_id"], {})
    assert step["reason"] == "disconnected"
    await hass.async_block_till_done()
    assert dict(entry.data) == {}
    await clock.go(20)
    assert server.call_count == 1
    assert float(value(hass, entry, "keep_level").state) == 80


async def test_connecting_again(hass, ready, clock, connected, server):
    show(hass)
    refusal(server, HTTPStatus.UNAUTHORIZED, "connection_ended")
    await start(hass, connected)
    await clock.go(20)
    flow = hass.config_entries.flow
    (step,) = flow.async_progress()
    _, step = await connect(hass, flow, step, server, {**ALLOWED, "key": "cvh_another-made-up-key"})
    assert step["reason"] == "reauth_successful"
    assert connected.data["account_key"] == "cvh_another-made-up-key"
    server.clear_requests()
    server.post(CALL, json=answer())
    await hass.async_block_till_done()
    await clock.go(20)
    assert server.call_count == 1


@pytest.mark.parametrize(
    ("problem", "said"),
    [
        (ClientConnectorDNSError(None, OSError()), "no_name"),
        (ClientConnectorError(None, OSError()), "no_way"),
        (TimeoutError(), "no_way"),
        (ClientConnectorCertificateError(None, OSError()), "no_answer"),
        (ServerDisconnectedError(), "no_answer"),
    ],
)
async def test_the_setup_says_why_it_did_not_connect(hass, ready, clock, entry, server, caplog, problem, said):
    show(hass)
    await start(hass, entry)
    flow = hass.config_entries.options
    step = await flow.async_init(entry.entry_id)
    step = await flow.async_configure(step["flow_id"], {"next_step_id": "connect"})
    server.post(CONNECTION, exc=problem)
    step = await flow.async_configure(step["flow_id"], {"more": {}})
    assert step["errors"] == {"base": said}
    assert type(problem).__name__ in caplog.text


async def test_a_key_for_another_address_is_not_taken(hass, ready, clock, entry, server):
    show(hass)
    await start(hass, entry)
    flow = hass.config_entries.options
    step = await flow.async_init(entry.entry_id)
    step = await flow.async_configure(step["flow_id"], {"next_step_id": "connect"})
    _, step = await connect(hass, flow, step, server, {**ALLOWED, "address": "https://example.com"})
    assert step["errors"] == {"base": "no_answer"}
    assert not entry.data


async def test_removing_the_integration_ends_the_connection(hass, ready, clock, connected, server, hass_storage):
    show(hass)
    server.post(CALL, json=answer())
    server.delete(CONNECTION, status=204)
    await start(hass, connected)
    await clock.go(30)
    assert "creavision.example" in hass_storage
    await hass.config_entries.async_remove(connected.entry_id)
    assert server.mock_calls[-1][0] == "DELETE"
    assert "creavision.example" not in hass_storage


def test_only_our_addresses():
    assert is_ours(SERVER)
    for wrong in (
        "http://connect.iot.creavision.tech", "https://creavision.tech.example.com", "https://example.com",
        "https://x@example.com/.creavision.tech", f"{SERVER}/", f"{SERVER}\n", "https://evilcreavision.tech",
    ):  # fmt: skip
        assert not is_ours(wrong)


async def test_no_place_without_one(hass):
    hass.config.latitude = hass.config.longitude = 0
    assert place(hass) is None

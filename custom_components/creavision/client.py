"""The four requests to the Creavision server. This is the only file that talks to anyone outside the home."""

from __future__ import annotations

from asyncio import timeout
import json
import re
from typing import Any

from aiohttp import ClientConnectorDNSError, ClientConnectorError, ClientError, ClientSession, ClientSSLError

from .const import VERSION

PROGRAM = {"program": "home-assistant", "version": VERSION}
PARTS = [{"name": "solar", "version": 1}]
OURS = re.compile(r"https://([a-z0-9-]+\.)+creavision\.tech")
TIMEOUT_S = 30
MOST_BYTES = 256 * 1024


class ServerError(Exception):
    """No usable answer: try again later."""

    code = "no_answer"


class Refused(ServerError):
    """The server said no, with a code and perhaps the seconds to wait."""

    def __init__(self, status: int, code: str, wait: int | None = None) -> None:
        """Keep what it said."""
        super().__init__(f"{status} {code}")
        self.code = code
        self.wait = wait


def is_ours(address: str) -> bool:
    """Whether an address belongs to Creavision. The key goes nowhere else."""
    return OURS.fullmatch(address) is not None


def _why(err: Exception) -> str:
    """What stood in the way, as far as the home can tell."""
    if isinstance(err, ClientConnectorDNSError):
        return "no_name"
    if isinstance(err, TimeoutError) or (isinstance(err, ClientConnectorError) and not isinstance(err, ClientSSLError)):
        return "no_way"
    return "no_answer"


async def _send(session: ClientSession, method: str, url: str, key: str | None, body: dict | None) -> Any:
    headers = {"Authorization": f"Bearer {key}"} if key else {}
    try:
        async with (
            timeout(TIMEOUT_S),
            # never followed elsewhere: a redirect would carry the readings with it
            session.request(method, url, json=body, headers=headers, allow_redirects=False) as answer,
        ):
            stream, raw = answer.content, b""
            while len(raw) <= MOST_BYTES and (more := await stream.read(MOST_BYTES + 1)):
                raw += more
            status, retry = answer.status, answer.headers.get("Retry-After", "")
    except (ClientError, TimeoutError, OSError) as err:
        problem = ServerError(f"no answer ({type(err).__name__})")
        problem.code = _why(err)
        raise problem from err
    if status == 204:
        return None
    try:
        data = json.loads(raw) if len(raw) <= MOST_BYTES else None
    except ValueError:
        data = None
    if not isinstance(data, dict):
        data = {}
    if status == 200 and data:
        return data
    code = data.get("code")
    wait = min(int(retry), 86400) if retry.isdecimal() else None
    raise Refused(status, code if isinstance(code, str) else "unknown", wait)


async def ask(session: ClientSession, address: str, request: str | None) -> dict:
    """Ask for a connection, or how the request stands."""
    body = {**PROGRAM, "parts": PARTS, **({"request": request} if request else {})}
    return await _send(session, "POST", f"{address}/connect/v1/connection", None, body)


async def end(session: ClientSession, address: str, key: str) -> None:
    """End the connection."""
    await _send(session, "DELETE", f"{address}/connect/v1/connection", key, None)


async def live(session: ClientSession, address: str, key: str, solar: dict) -> dict:
    """Send the values of the last minute."""
    return await _send(session, "POST", f"{address}/connect/v1/live", key, {**PROGRAM, "solar": solar})


async def call(session: ClientSession, address: str, key: str, sent_at: str, parts: dict) -> dict:
    """Send what is new and get what is new."""
    return await _send(
        session, "POST", f"{address}/connect/v1/call", key, {**PROGRAM, "sent_at": sent_at, "parts": parts}
    )

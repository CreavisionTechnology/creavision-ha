#!/usr/bin/env python3
"""Look for things that must never be in this public repository.

It reads the tracked files, and every commit's message, authors and added lines, for:
network addresses (IPv4), hardware (MAC) addresses, e-mail addresses, and links to private places.
Secrets such as keys and tokens are gitleaks' job (see .github/workflows/public.yml).

Examples in this repository use the addresses reserved for documentation: 192.0.2.x, 198.51.100.x, 203.0.113.x,
00:00:5E:00:53:xx, and names under example.com.
"""

from __future__ import annotations

import ipaddress
import re
import subprocess
import sys

IPV4 = re.compile(r"(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.]*\d)")
MAC = re.compile(r"(?<![0-9A-Fa-f:-])[0-9A-Fa-f]{2}([:-])(?:[0-9A-Fa-f]{2}\1){4}[0-9A-Fa-f]{2}(?![0-9A-Fa-f:-])")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
LOCAL_NAME = re.compile(r"\b[\w-]+\.(?:int\.creavision\.tech|local|lan)\b", re.I)
PRIVATE_LINK = re.compile(r"claude\.ai/(?:code|project|chat)\b", re.I)

DOC_NETWORKS = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]
MAIL_ALLOWED = ("@users.noreply.github.com", "@example.com", "@example.org")
MAIL_ALLOWED_EXACT = {"noreply@github.com", "noreply@anthropic.com", "git@github.com"}
NAMES_ALLOWED = {"homeassistant.local"}  # Home Assistant's own default name


def problems(text: str) -> list[str]:
    """Return what is wrong with a text, one short line each. The value itself is not repeated."""
    found = []
    for m in IPV4.finditer(text):
        try:
            address = ipaddress.ip_address(m.group())
        except ValueError:
            continue
        special = address.is_loopback or address.is_unspecified or address.is_multicast or address.is_reserved
        if not special and not any(address in n for n in DOC_NETWORKS):
            found.append("network address")
    for m in MAC.finditer(text):
        if not m.group().replace("-", ":").upper().startswith("00:00:5E:00:53:"):
            found.append("hardware address")
    for m in EMAIL.finditer(text):
        mail = m.group().lower()
        if mail not in MAIL_ALLOWED_EXACT and not mail.endswith(MAIL_ALLOWED):
            found.append("e-mail address")
    for m in LOCAL_NAME.finditer(text):
        if m.group().lower() not in NAMES_ALLOWED:
            found.append("name of a machine on a private network")
    if PRIVATE_LINK.search(text):
        found.append("link to a private project")
    return found


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout.decode("utf-8", "replace")


def check_files() -> list[str]:
    out = []
    for name in git("ls-files", "-z").split("\0"):
        if not name:
            continue
        out += [f"{name}: file name: {p}" for p in problems(name)]
        # the staged content, which is what a commit publishes
        for number, line in enumerate(git("show", f":{name}").splitlines(), 1):
            out += [f"{name}:{number}: {p}" for p in problems(line)]
    return out


def check_history() -> list[str]:
    out = []
    for commit in git("rev-list", "HEAD").split():
        # GitHub writes a merge or an edit on its site with the address that the person's own GitHub settings give it.
        # Nothing here can change that, so only the message of such a commit is checked.
        by_github = git("show", "-s", "--format=%ce", commit).strip() == "noreply@github.com"
        head = git("show", "-s", "--format=%B" if by_github else "--format=%an <%ae>%n%cn <%ce>%n%B", commit)
        out += [f"commit {commit[:10]}: message or author: {p}" for p in problems(head)]
        file = "?"
        patch = git("show", "--format=", "--no-ext-diff", "--text", "-U0", "-m", commit)
        for line in patch.splitlines():
            if line.startswith("+++ "):
                file = line[4:].removeprefix("b/")
            elif line.startswith("+"):
                out += [f"commit {commit[:10]}: {file}: {p}" for p in problems(line[1:])]
    return out


def main() -> int:
    found = list(dict.fromkeys(check_files() + check_history()))
    for line in found:
        print(line)
    if found:
        print(f"\n{len(found)} problem(s). Everything pushed here is public for good: fix it before pushing.")
        return 1
    print("check_public: nothing private found")
    return 0


if __name__ == "__main__":
    sys.exit(main())

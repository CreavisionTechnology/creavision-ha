"""The sentences of the check step. Home Assistant's translations cannot put a sentence together from readings."""

from __future__ import annotations

from .rules import QUIET_W, Readings

WORDS = {
    "en": {
        "sun": "The sun gives {w}.",
        "house": "The house uses {w}.",
        "charging": "The battery is charging with {w}.",
        "discharging": "The battery gives {w}.",
        "resting": "The battery is resting.",
        "level": "The battery is at {p} %.",
        "buying": "You buy {w} from the grid.",
        "selling": "You send {w} to the grid.",
        "no_grid": "Nothing is bought from the grid.",
        "m_sun": "The sun has no value now.",
        "m_house": "The house has no value now.",
        "m_battery": "The battery's power has no value now.",
        "m_level": "The battery's percent has no value now.",
        "m_grid": "The grid has no value now.",
    },
    "ro": {
        "sun": "Soarele dă {w}.",
        "house": "Casa consumă {w}.",
        "charging": "Bateria se încarcă cu {w}.",
        "discharging": "Bateria dă {w}.",
        "resting": "Bateria stă.",
        "level": "Bateria este la {p} %.",
        "buying": "Cumperi {w} din rețea.",
        "selling": "Trimiți {w} în rețea.",
        "no_grid": "Nu se cumpără nimic din rețea.",
        "m_sun": "Soarele nu are valoare acum.",
        "m_house": "Casa nu are valoare acum.",
        "m_battery": "Puterea bateriei nu are valoare acum.",
        "m_level": "Procentul bateriei nu are valoare acum.",
        "m_grid": "Rețeaua nu are valoare acum.",
    },
}


def describe(r: Readings, language: str) -> str:
    """Say in words what is read now."""
    words = WORDS["ro" if language.startswith("ro") else "en"]

    def say(key: str, watts: float = 0) -> str:
        return words[key].format(w=f"{abs(watts):.0f} W", p=f"{r.level or 0:.0f}")

    def turn(watts: float | None, plus: str, minus: str, still: str, none: str) -> str:
        if watts is None:
            return say(none)
        return say(still) if abs(watts) < QUIET_W else say(plus if watts > 0 else minus, watts)

    lines = [
        say("m_sun") if r.solar is None else say("sun", r.solar),
        say("m_house") if r.house is None else say("house", r.house),
        say("m_level") if r.level is None else say("level"),
        turn(r.battery, "charging", "discharging", "resting", "m_battery"),
        turn(r.grid, "buying", "selling", "no_grid", "m_grid"),
    ]
    return "\n".join(f"- {line}" for line in lines)

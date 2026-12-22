"""BTWB widget API -> structured blocks. One block per distinct workout, with the levels it applies to."""
import re
from dataclasses import dataclass, field

import requests

from . import settings

LEVELS = ["Rx", "Intermediate", "Beginner", "Masters 55+", "At-Home"]
_STRENGTH = re.compile(r"^Lifting|^[A-Za-z][A-Za-z\- ]+ ?: ?\d+(-\d+)+|^[A-Za-z][A-Za-z\- ]+ ?: ?\d+ ?@")


@dataclass(frozen=True)
class Block:
    kind: str  # wod | strength | skill | event
    name: str
    text: str
    levels: tuple[str, ...]  # ("all",) when it applies to everyone


def classify(title: str, name: str) -> str:
    if "12 Days" in title or re.search(r"\bevent\b", title, re.I):
        return "event"
    if title == "Skill Work":
        return "skill"
    if _STRENGTH.search(name):
        return "strength"
    return "wod"


def levels_of(title: str) -> tuple[str, ...]:
    if title == "Skill Work":
        return ("all",)
    found = tuple(p.strip().replace("Rx'd", "Rx") for p in title.split("/") if p.strip())
    return found or ("all",)


def parse_day(entries: list[dict]) -> list[Block]:
    """Entries come with wod_title (levels or block label) and workout{workout_name, workout_description}."""
    blocks, seen = [], set()
    for e in entries:
        w = e.get("workout") or {}
        name = (w.get("workout_name") or e.get("name") or "").strip()
        text = (w.get("workout_description") or e.get("desc") or "").replace("\r", "").strip()
        title = e.get("wod_title") or e.get("title") or ""
        b = Block(classify(title, name), name, text, levels_of(title))
        if b not in seen:
            seen.add(b)
            blocks.append(b)
    return blocks


def fetch_raw(day: str) -> list[dict]:
    """Raw BTWB entries for one day, main track only (track_ids is the gym's MAIN track)."""
    r = requests.get(
        settings.BTWB_API_URL,
        params={"track_ids": settings.BTWB_TRACK_ID, "date": day, "sections": "all"},
        headers={"Authorization": f"Bearer {settings.BTWB_API_KEY}",
                 "Accept": "application/vnd.btwb.v1.webwidgets+json"},
        timeout=15,
    )
    r.raise_for_status()
    return [e for ws in r.json().get("wodsets", []) for e in ws.get("entries", [])]


def fetch_day(day: str) -> list[Block]:
    return parse_day(fetch_raw(day))


_LB = re.compile(r"(\d+(?:/\d+)?)(,?\s*)lbs?\b")


def to_metric(text: str) -> str:
    """'95/65 lbs' -> '43/29 kg (95/65 lb)'. Leaves everything else untouched."""
    def conv(m: re.Match) -> str:
        kg = "/".join(str(round(int(x) * 0.4536)) for x in m.group(1).split("/"))
        return f"{kg} kg ({m.group(1)} lb)"
    return _LB.sub(conv, text)

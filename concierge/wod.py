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
    variant: str = ""  # "Option A", "2", "Wall Ball Challenge": what is left of the BTWB label once levels are removed


def classify(title: str, name: str) -> str:
    if "12 Days" in title or re.search(r"\bevent\b", title, re.I):
        return "event"
    if title.strip().lower().startswith("skill work"):
        return "skill"
    if _STRENGTH.search(name):
        return "strength"
    return "wod"


_LEVEL_RX = [
    ("Rx", re.compile(r"\brx'?d?\b", re.I)),
    ("Intermediate", re.compile(r"\bintermediate\b", re.I)),
    ("Beginner", re.compile(r"\bbeginner\b", re.I)),
    ("Masters 55+", re.compile(r"\bmasters(?:\s*55\+?)?(?!\w)", re.I)),
    ("At-Home", re.compile(r"\bat[- ]?home\b", re.I)),
]
_NOISE = re.compile(r"^skill work\b|^[\s/&,+-]+|[\s/&,+-]+$", re.I)


def levels_of(title: str) -> tuple[str, ...]:
    return label_of(title)[0]


def label_of(title: str) -> tuple[tuple[str, ...], str]:
    """BTWB titles are free text: "Rx/Intermediate", "Option A - Rxd", "Masters 55+ 2", "Wall Ball Challenge".
    Returns (levels it applies to, leftover label). No level found means it applies to everyone."""
    rest, found = title, []
    for name, rx in _LEVEL_RX:
        if rx.search(rest):
            found.append(name)
            rest = rx.sub(" ", rest)
    rest = re.sub(r"\s+", " ", _NOISE.sub("", re.sub(r"\s+", " ", rest))).strip()
    rest = re.sub(r"^(skill work)\s*[-:]?\s*", "", rest, flags=re.I).strip(" -/")
    return (tuple(found) or ("all",)), rest


def parse_day(entries: list[dict]) -> list[Block]:
    """Entries come with wod_title (levels or block label) and workout{workout_name, workout_description}."""
    blocks, seen = [], set()
    for e in entries:
        w = e.get("workout") or {}
        name = (w.get("workout_name") or e.get("name") or "").strip()
        text = (w.get("workout_description") or e.get("desc") or "").replace("\r", "").strip()
        title = e.get("wod_title") or e.get("title") or ""
        levels, variant = label_of(title)
        b = Block(classify(title, name), name, text, levels, variant)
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


_NUM = r"\d+(?:\.\d+)?"
_PAIR = rf"{_NUM}(?:/{_NUM})*"
_DUAL_KG = re.compile(rf"({_PAIR})\s?kg\s*\(\s*({_PAIR})\s?lbs?\s*\)", re.I)  # "20/16 kg (45/35 lb)"
_DUAL_LB = re.compile(rf"({_PAIR})\s?lbs?\s*\(\s*({_PAIR})\s?kg\s*\)", re.I)  # "45/35 lbs (20/16 kg)"
_LB = re.compile(rf"({_PAIR})\s?lbs?\b", re.I)
_KG = re.compile(rf"({_PAIR})\s?kg\b", re.I)
_FT = re.compile(rf"({_PAIR})\s?(?:ft|feet|foot)\b", re.I)
_IN = re.compile(rf"({_PAIR})\s?(?:in|inch|inches)\b(?![ \t]+\d)", re.I)
_YD = re.compile(rf"({_PAIR})\s?(?:yd|yds|yards?)\b", re.I)
_MI = re.compile(rf"({_PAIR})\s?(?:mi|miles?)\b", re.I)
_POOD = re.compile(rf"({_PAIR})\s?poods?\b", re.I)


def _fmt(x: float) -> str:
    return str(int(x)) if x == int(x) else f"{x:.1f}".rstrip("0").rstrip(".")


def _each(pair: str, fn) -> str:
    return "/".join(_fmt(fn(float(x))) for x in pair.split("/"))


def _half(x: float) -> float:
    return round(x * 2) / 2


def _nearest(x: float, step: int) -> float:
    return float(step * round(x / step))


def to_metric(text: str) -> str:
    """Imperial -> metric, nothing else touched. '225/155 lbs' -> '102/70 kg', '50 ft' -> '15 m', '24/20 in' -> '60/50 cm'.
    A text that already gives both ('20/16 kg (45/35 lb)') keeps the kg."""
    text = _DUAL_KG.sub(lambda m: m.group(1) + " kg", text)
    text = _DUAL_LB.sub(lambda m: m.group(2) + " kg", text)
    text = _LB.sub(lambda m: _each(m.group(1), lambda x: round(x * 0.45359)) + " kg", text)
    text = _POOD.sub(lambda m: _each(m.group(1), lambda x: round(x * 16.38)) + " kg", text)
    text = _FT.sub(lambda m: _each(m.group(1), lambda x: _half(x * 0.3048)) + " m", text)
    text = _YD.sub(lambda m: _each(m.group(1), lambda x: _half(x * 0.9144)) + " m", text)
    text = _MI.sub(lambda m: _each(m.group(1), lambda x: round(x * 1.609, 1)) + " km", text)
    return _IN.sub(lambda m: _each(m.group(1), lambda x: _nearest(x * 2.54, 5)) + " cm", text)


def _lb_of_kg(x: float) -> float:
    lb = x * 2.2046
    return _nearest(lb, 5) if lb >= 10 else float(round(lb))


def to_imperial(text: str) -> str:
    """Metric -> imperial for weights: '22.5/15 kg' -> '50/35 lb'. A text giving both keeps the lb. Distances stay as written."""
    text = _DUAL_KG.sub(lambda m: m.group(2) + " lb", text)
    text = _DUAL_LB.sub(lambda m: m.group(1) + " lb", text)
    return _KG.sub(lambda m: _each(m.group(1), _lb_of_kg) + " lb", text)

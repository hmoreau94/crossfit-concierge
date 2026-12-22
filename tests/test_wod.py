import json
from pathlib import Path

from concierge.wod import parse_day, to_metric

DAYS = json.loads((Path(__file__).parent / "fixtures" / "btwb_main_week.json").read_text())


def entries(day):
    return [{"wod_title": e["title"], "workout": {"workout_name": e["name"], "workout_description": e["desc"]}} for e in DAYS[day]]


def test_levels_and_skill_block():
    blocks = parse_day(entries("2026-12-23"))
    skill = [b for b in blocks if b.kind == "skill"]
    assert skill and skill[0].levels == ("all",)
    rx = [b for b in blocks if b.kind == "wod" and "Rx" in b.levels]
    assert rx and "Back Squats" in rx[0].text


def test_lifting_day_is_strength_for_everyone():
    (b,) = parse_day(entries("2026-12-22"))
    assert b.kind == "strength" and set(b.levels) == {"Rx", "Intermediate", "Beginner", "Masters 55+"}


def test_event_day():
    assert any(b.kind == "event" for b in parse_day(entries("2026-12-25")))


def test_metric_conversion():
    assert to_metric("Back Squats, 225/155 lbs") == "Back Squats, 102/70 kg (225/155 lb)"

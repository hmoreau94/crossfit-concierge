import json
from pathlib import Path

from concierge.wod import classify, label_of, parse_day, to_imperial, to_metric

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
    assert to_metric("Back Squats, 225/155 lbs") == "Back Squats, 102/70 kg"


def test_distances_and_heights_convert():
    assert to_metric("10 Shuttle Runs, 50 ft") == "10 Shuttle Runs, 15 m"
    assert to_metric("12 Step Overs, 50/35 lbs, 24/20 in\n24 Snatches") == "12 Step Overs, 23/16 kg, 60/50 cm\n24 Snatches"
    assert to_metric("Run 1 mi") == "Run 1.6 km"


def test_already_dual_text_is_not_converted_twice():
    assert to_metric("Power Clean, 20/16 kg (45/35 lb)") == "Power Clean, 20/16 kg"
    assert to_imperial("Power Clean, 20/16 kg (45/35 lb)") == "Power Clean, 45/35 lb"


def test_imperial_from_metric_only_text():
    assert to_imperial("Thruster, 22.5/15 kg") == "Thruster, 50/35 lb"
    assert to_imperial("Row 500 m, 50 ft") == "Row 500 m, 50 ft"


def test_free_text_titles_give_levels_and_variant():
    assert label_of("Rx/Intermediate") == (("Rx", "Intermediate"), "")
    assert label_of("Option A - Rxd") == (("Rx",), "Option A")
    assert label_of("Masters 55+ 2") == (("Masters 55+",), "2")
    assert label_of("Wall Ball Challenge") == (("all",), "Wall Ball Challenge")
    assert label_of("Skill Work - Rx") == (("Rx",), "")
    assert classify("Skill Work - Option 1", "x") == "skill"

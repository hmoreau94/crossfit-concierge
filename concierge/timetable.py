"""Detect the gym's usual weekly timetable from the upcoming schedule."""
from collections import defaultdict
from dataclasses import dataclass, field

from .models import Session


@dataclass
class Slot:
    weekday: int
    time: str
    type: str
    names: list[str] = field(default_factory=list)
    capacity: int = 0
    weeks_seen: int = 0


def _week_key(s: Session) -> str:
    monday = s.start.date().toordinal() - s.start.weekday()
    return str(monday)


def usual_slots(sessions: list[Session], min_share: float = 0.5, min_days_per_week: int = 5) -> list[Slot]:
    """Slots (weekday, time, type) present in at least min_share of the representative weeks.

    Half is enough: a single closed day (a Saturday off) must not hide a usual class.

    A week is representative when it has sessions on >= min_days_per_week days, which
    drops partial first/last weeks and holiday weeks (closed days are rare, not the norm).
    """
    days_by_week: dict[str, set] = defaultdict(set)
    for s in sessions:
        days_by_week[_week_key(s)].add(s.start.date())
    good = {w for w, d in days_by_week.items() if len(d) >= min_days_per_week}
    if not good:
        return []
    seen: dict[tuple, dict] = defaultdict(lambda: {"weeks": set(), "names": set(), "cap": 0})
    for s in sessions:
        w = _week_key(s)
        if w not in good:
            continue
        o = seen[(s.start.weekday(), s.start.strftime("%H:%M"), s.type)]
        o["weeks"].add(w)
        o["names"].add(s.name)
        o["cap"] = max(o["cap"], s.capacity)
    out = [
        Slot(k[0], k[1], k[2], sorted(o["names"]), o["cap"], len(o["weeks"]))
        for k, o in seen.items()
        if len(o["weeks"]) >= min_share * len(good)
    ]
    return sorted(out, key=lambda x: (x.weekday, x.time, x.type))

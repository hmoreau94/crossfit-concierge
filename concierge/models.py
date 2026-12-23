"""Plain data objects shared by the engine."""
from dataclasses import dataclass
from datetime import datetime

# Deciplus activity ids seen at the gym -> label shown in the app.
ACTIVITY_TYPES = {1: "CrossFit", 19: "Hyrox", 4: "Spé", 2: "Open Gym", 3: "Intro"}
HIDDEN_BY_DEFAULT = {"Open Gym", "Intro"}
# Session statuses meaning the member holds a place (booked, or on the waitlist).
HELD_STATUSES = frozenset({"registered", "registered-waiting-list", "waiting-list-registered"})


@dataclass(frozen=True)
class Session:
    """One class on the Deciplus schedule."""
    id: int
    activity_id: int
    name: str
    start: datetime  # timezone-aware
    duration: int  # seconds
    capacity: int
    booked: int
    bookable_at: datetime
    status: str  # available | full | registered | registered-waiting-list | ...

    @property
    def type(self) -> str:
        return ACTIVITY_TYPES.get(self.activity_id, f"activity-{self.activity_id}")

    @classmethod
    def from_json(cls, d: dict) -> "Session":
        fmt = "%Y-%m-%dT%H:%M:%S%z"
        return cls(
            id=d["id"],
            activity_id=d["activityId"],
            name=" ".join(d["description"].split()),
            start=datetime.strptime(d["startDate"], fmt),
            duration=d["duration"],
            capacity=d["maxBookings"],
            booked=d.get("bookedMembers", 0),
            bookable_at=datetime.strptime(d["bookable_at"], fmt),
            status=(d.get("status") or {}).get("status", "unknown"),
        )


@dataclass(frozen=True)
class Rule:
    """A weekly auto-booking rule: weekday (0=Mon) + time + class type, optionally one exact class name."""
    weekday: int
    time: str  # "HH:MM", gym local time
    type: str
    exact_name: str | None = None

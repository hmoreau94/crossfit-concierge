"""Request and response shapes of the JSON API, with plain-language validation messages."""
import re
from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .models import ACTIVITY_TYPES

TYPES = sorted(set(ACTIVITY_TYPES.values()))
_TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _check_weekday(v: int) -> int:
    if not 0 <= v <= 6:
        raise ValueError("Weekday must be between 0 (Monday) and 6 (Sunday).")
    return v


def _check_time(v: str) -> str:
    if not _TIME.match(v):
        raise ValueError("Time must look like 07:00 (24-hour, gym local time).")
    return v


def _check_type(v: str) -> str:
    if v not in TYPES:
        raise ValueError(f"Class type must be one of: {', '.join(TYPES)}.")
    return v


def _check_name(v: str | None) -> str | None:
    v = " ".join(v.split()) if v else None
    if v and len(v) > 100:
        raise ValueError("The class name is too long (100 characters max).")
    return v or None


class RuleIn(BaseModel):
    weekday: int
    time: str
    type: str
    exact_name: str | None = None
    enabled: bool = True

    _w = field_validator("weekday")(_check_weekday)
    _t = field_validator("time")(_check_time)
    _ty = field_validator("type")(_check_type)
    _n = field_validator("exact_name")(_check_name)


class RulePatch(BaseModel):
    weekday: int | None = None
    time: str | None = None
    type: str | None = None
    exact_name: str | None = None
    enabled: bool | None = None

    @field_validator("weekday")
    @classmethod
    def _w(cls, v):
        return v if v is None else _check_weekday(v)

    @field_validator("time")
    @classmethod
    def _t(cls, v):
        return v if v is None else _check_time(v)

    @field_validator("type")
    @classmethod
    def _ty(cls, v):
        return v if v is None else _check_type(v)

    _n = field_validator("exact_name")(_check_name)


class RuleOut(BaseModel):
    id: int
    weekday: int
    time: str
    type: str
    exact_name: str | None
    enabled: bool


class AwayIn(BaseModel):
    """The away period. Both days are included. first = last = null removes it."""
    first: date | None = Field(default=None, alias="from")
    last: date | None = Field(default=None, alias="to")
    cancel_bookings: bool = False  # also cancel the classes already booked inside the period

    model_config = ConfigDict(populate_by_name=True)

    @model_validator(mode="after")
    def _both_or_none(self):
        if (self.first is None) != (self.last is None):
            raise ValueError("send both from and to, or neither to remove the period")
        return self

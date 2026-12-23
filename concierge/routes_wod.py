"""/api/wod: main track, cached, grouped by day and level."""
from datetime import date

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, field_validator

from . import store, wod_service
from .errors import ApiError
from .routes_rules import current_user, svc

router = APIRouter(prefix="/api")


@router.get("/wod")
def wod_week(start: date | None = None, days: int = Query(7), recheck: bool = False, s=Depends(svc), user=Depends(current_user)):
    """`recheck`: ask BTWB again about days it recently said were not published (pull to refresh)."""
    if not 1 <= days <= 14:
        raise ApiError(422, "invalid", "Check your entry", "Ask for between 1 and 14 days.", "days")
    return wod_service.week_view(s, start or s.now().date(), days, recheck)


@router.get("/wod/{day}")
def wod_day(day: date, s=Depends(svc), user=Depends(current_user)):
    return wod_service.week_view(s, day, 1)["days"][0]


class WarmupIn(BaseModel):
    text: str | None = None

    @field_validator("text")
    @classmethod
    def _len(cls, v):
        if v and len(v) > 2000:
            raise ValueError("The warm-up is too long (2000 characters max).")
        return v.strip() if v else None


@router.put("/wod/{day}/warmup")
def put_warmup(day: date, body: WarmupIn, s=Depends(svc), user=Depends(current_user)):
    """Manual warm-up text for a day (admin only). BTWB has no warm-up data. Empty text clears it."""
    if not user["is_admin"]:
        raise ApiError(403, "forbidden", "Admins only", "Only an admin can write the warm-up.")
    store.set_warmup(s.db, day.isoformat(), body.text)
    return {"date": day.isoformat(), "warmup": body.text}

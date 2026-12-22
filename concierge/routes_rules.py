"""/api/rules CRUD and the holiday pause."""
import sqlite3
from sqlite3 import IntegrityError

from fastapi import APIRouter, Depends, Request, Response

from . import auth, store
from .errors import ApiError
from .schemas import PauseIn, RuleIn, RuleOut, RulePatch

router = APIRouter(prefix="/api")


def svc(request: Request):
    return request.app.state.services


def current_user(request: Request, s=Depends(svc)) -> sqlite3.Row:
    """The signed-in user, from the session cookie. 401 when there is none."""
    token = request.cookies.get(auth.COOKIE)
    user = auth.user_for_token(s.db, token) if token else None
    if user is None:
        raise ApiError(401, "signed_out", "Please sign in", "Your session ended. Sign in again to continue.")
    return user


def admin_user(user=Depends(current_user)) -> sqlite3.Row:
    if not user["is_admin"]:
        raise ApiError(403, "forbidden", "Admins only", "Only an admin can do this.")
    return user


def _out(r: sqlite3.Row) -> RuleOut:
    return RuleOut(id=r["id"], weekday=r["weekday"], time=r["time"], type=r["type"],
                   exact_name=r["exact_name"], enabled=bool(r["enabled"]))


def _dup() -> ApiError:
    return ApiError(409, "duplicate", "You already have this class",
                    "A rule for this day, time and class type already exists. Edit it instead.")


def _not_found() -> ApiError:
    return ApiError(404, "not_found", "Rule not found", "That rule doesn’t exist any more. Refresh and try again.")


@router.get("/rules", response_model=list[RuleOut])
def list_rules(s=Depends(svc), user=Depends(current_user)):
    return [_out(r) for r in store.list_rules(s.db, user["id"])]


@router.post("/rules", response_model=RuleOut, status_code=201)
def create_rule(body: RuleIn, s=Depends(svc), user=Depends(current_user)):
    try:
        rid = store.insert_rule(s.db, user["id"], body.weekday, body.time, body.type, body.exact_name, body.enabled)
    except IntegrityError:
        s.db.rollback()
        raise _dup()
    return _out(store.get_rule(s.db, user["id"], rid))


@router.patch("/rules/{rule_id}", response_model=RuleOut)
def patch_rule(rule_id: int, body: RulePatch, s=Depends(svc), user=Depends(current_user)):
    if store.get_rule(s.db, user["id"], rule_id) is None:
        raise _not_found()
    try:
        store.update_rule(s.db, rule_id, **body.model_dump(exclude_unset=True))
    except IntegrityError:
        s.db.rollback()
        raise _dup()
    return _out(store.get_rule(s.db, user["id"], rule_id))


@router.delete("/rules/{rule_id}", status_code=204)
def delete_rule(rule_id: int, s=Depends(svc), user=Depends(current_user)):
    if store.get_rule(s.db, user["id"], rule_id) is None:
        raise _not_found()
    store.delete_rule(s.db, rule_id)
    return Response(status_code=204)


@router.get("/pause")
def get_pause(user=Depends(current_user)):
    return {"paused": bool(user["paused_until"]), "until": user["paused_until"]}


@router.put("/pause")
def put_pause(body: PauseIn, s=Depends(svc), user=Depends(current_user)):
    """Holiday pause: nothing is booked for classes before the return date. until=null resumes."""
    if body.until is not None and body.until <= s.now().date():
        raise ApiError(422, "invalid", "Pick a later date", "The return date must be after today.", "until")
    store.set_pause(s.db, user["id"], body.until.isoformat() if body.until else None)
    return {"paused": body.until is not None, "until": body.until.isoformat() if body.until else None}

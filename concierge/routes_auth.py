"""Sign-in, invites, the user's own Deciplus login, and the admin's user list."""
import logging
import re
import sqlite3

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, field_validator

from . import auth, settings, store
from .deciplus import DeciplusAuthError, DeciplusError, DeciplusRateLimited
from .errors import ApiError
from .routes_rules import admin_user, current_user, svc

log = logging.getLogger("concierge.auth")
router = APIRouter(prefix="/api")
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _email(v: str) -> str:
    v = v.strip().lower()
    if not EMAIL.match(v) or len(v) > 200:
        raise ValueError("Enter a valid email address.")
    return v


def _password(v: str) -> str:
    if len(v) < auth.MIN_PASSWORD:
        raise ValueError(f"Use at least {auth.MIN_PASSWORD} characters.")
    if len(v) > 200:
        raise ValueError("That password is too long.")
    return v


class LoginIn(BaseModel):
    email: str
    password: str

    _e = field_validator("email")(lambda cls, v: _email(v))


class AcceptIn(BaseModel):
    name: str
    password: str
    email: str | None = None

    @field_validator("name")
    @classmethod
    def _n(cls, v):
        v = " ".join(v.split())
        if not 1 <= len(v) <= 60:
            raise ValueError("Enter your first name.")
        return v

    _p = field_validator("password")(lambda cls, v: _password(v))

    @field_validator("email")
    @classmethod
    def _m(cls, v):
        return _email(v) if v else None


class DeciplusIn(BaseModel):
    email: str
    password: str

    _e = field_validator("email")(lambda cls, v: _email(v))


class PasswordIn(BaseModel):
    current: str
    new: str

    _p = field_validator("new")(lambda cls, v: _password(v))


class InviteIn(BaseModel):
    email: str
    name: str | None = None

    _e = field_validator("email")(lambda cls, v: _email(v))


def _set_cookie(resp: Response, token: str) -> None:
    resp.set_cookie(auth.COOKIE, token, max_age=auth.SESSION_DAYS * 86400, httponly=True, samesite="lax",
                    secure=settings.PUBLIC_URL.startswith("https://"), path="/")


def _resets(s, inv):
    """The account a password reset link is for, or None for an invite (the first admin's adopts an account without a password)."""
    user = store.get_user(s.db, inv["user_id"]) if inv["user_id"] else None
    return user if user and user["password_hash"] else None


def me_out(s, user) -> dict:
    return {"authenticated": True, "id": user["id"], "name": user["name"], "email": user["email"],
            "is_admin": bool(user["is_admin"]), "has_deciplus": store.has_credentials(user),
            "deciplus_email": user["deciplus_email"]}


@router.get("/session")
def session(request: Request, s=Depends(svc)):
    """Who is signed in. Never an error: the app calls it first to decide between sign-in and the app."""
    token = request.cookies.get(auth.COOKIE)
    user = auth.user_for_token(s.db, token) if token else None
    return me_out(s, user) if user else {"authenticated": False}


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, s=Depends(svc)):
    # Behind the Cloudflare tunnel every request comes from the tunnel's address, so use the visitor address it forwards.
    ip = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "?")
    key = ip + "|" + body.email.lower()
    if auth.too_many_failures(key) or auth.too_many_failures("email|" + body.email.lower(), 30):
        raise ApiError(429, "too_many", "Too many tries", "Wait a few minutes, then try again.")
    user = store.user_by_email(s.db, body.email)
    if not auth.verify_password(body.password, user["password_hash"] if user else None):
        auth.note_failure(key)
        auth.note_failure("email|" + body.email.lower())  # a cap per account too, whoever the attacker's address looks like
        raise ApiError(401, "bad_login", "Wrong email or password", "Check them and try again.")
    auth.clear_failures(key)
    _set_cookie(response, auth.create_session(s.db, user["id"]))
    return me_out(s, user)


@router.post("/logout", status_code=204)
def logout(request: Request, s=Depends(svc)):
    token = request.cookies.get(auth.COOKIE)
    if token:
        auth.end_session(s.db, token)
    r = Response(status_code=204)
    r.delete_cookie(auth.COOKIE, path="/")
    return r


# --- invites ---------------------------------------------------------------------

@router.get("/invites/{code}")
def invite_info(code: str, s=Depends(svc)):
    inv = auth.get_invite(s.db, code)
    if inv is None:
        raise ApiError(404, "invite_invalid", "This invite doesn’t work", "It may have been used or expired. Ask for a new one.")
    return {"email": inv["email"], "name": inv["name"], "is_admin": bool(inv["is_admin"]), "reset": _resets(s, inv) is not None}


@router.post("/invites/{code}/accept")
def accept_invite(code: str, body: AcceptIn, response: Response, s=Depends(svc)):
    inv = auth.get_invite(s.db, code)
    if inv is None:
        raise ApiError(404, "invite_invalid", "This invite doesn’t work", "It may have been used or expired. Ask for a new one.")
    email = inv["email"] or body.email
    if not email:
        raise ApiError(422, "invalid", "Check your entry", "Enter your email address.", "email")
    h = auth.hash_password(body.password)
    # Claim the invite first, in one statement: two simultaneous accepts must not both get through
    # (the second would overwrite the first admin's password on an adopt).
    claimed = s.db.execute("UPDATE invites SET used = 1 WHERE code = ? AND used = 0", (code,))
    s.db.commit()
    if claimed.rowcount != 1:
        raise ApiError(404, "invite_invalid", "This invite doesn’t work", "It may have been used or expired. Ask for a new one.")
    try:
        if resets := _resets(s, inv):  # only the password changes: name, role, classes and Deciplus login stay
            auth.set_password(s.db, resets["id"], h)
            user = store.get_user(s.db, resets["id"])
        elif inv["user_id"]:  # first admin invite adopts the account that existed before sign-in
            user = store.adopt_user(s.db, inv["user_id"], email, body.name, h, bool(inv["is_admin"]))
        else:
            if store.user_by_email(s.db, email):
                raise ApiError(409, "exists", "You already have an account", "Sign in instead.", "email")
            user = store.create_user(s.db, email, body.name, h, bool(inv["is_admin"]))
    except (sqlite3.IntegrityError, ApiError) as e:
        s.db.rollback()
        s.db.execute("UPDATE invites SET used = 0 WHERE code = ?", (code,))  # nothing was created: the invite stays usable
        s.db.commit()
        if isinstance(e, ApiError):
            raise
        raise ApiError(409, "exists", "You already have an account", "Sign in instead.", "email")
    _set_cookie(response, auth.create_session(s.db, user["id"]))
    return me_out(s, user)


# --- the user's own Deciplus login -------------------------------------------------

@router.post("/me/deciplus")
def set_deciplus(body: DeciplusIn, s=Depends(svc), user=Depends(current_user)):
    """Check the login read-only against Deciplus, then store the password encrypted. Never echoed back."""
    if s.verify_login is None or s.box is None:
        raise ApiError(503, "unavailable", "Not available", "This server can’t check Deciplus logins right now.")
    try:
        s.verify_login(body.email, body.password)
    except DeciplusAuthError:
        # Phones tend to fill in the password saved for this app instead of the Deciplus one: say so when that is what happened.
        same = auth.verify_password(body.password, user["password_hash"])
        log.warning("user %s: Deciplus login refused; password typed is this app's own: %s", user["id"], "yes" if same else "no")
        raise ApiError(422, "deciplus_refused", "Deciplus refused this login", "Check that it works on the gym’s Deciplus site (link above). The Deciplus phone app can have a different password.", "password")
    except DeciplusRateLimited:
        raise ApiError(503, "retry", "Deciplus is busy", "Wait a minute and try again.")
    except DeciplusError as e:
        log.warning("user %s: Deciplus login could not be checked: %s", user["id"], e)
        raise ApiError(503, "retry", "Can’t reach Deciplus", "Try again in a few minutes.")
    store.set_deciplus(s.db, user["id"], body.email, s.box.encrypt(body.password))
    from . import sync
    sync.sync_schedule(s, store.get_user(s.db, user["id"]), force=True)
    return me_out(s, store.get_user(s.db, user["id"]))


@router.delete("/me/deciplus", status_code=204)
def remove_deciplus(s=Depends(svc), user=Depends(current_user)):
    """Forget the stored Deciplus login and the saved schedule. Rules stay."""
    store.clear_deciplus(s.db, user["id"])
    return Response(status_code=204)


@router.post("/me/password", status_code=204)
def change_password(body: PasswordIn, request: Request, s=Depends(svc), user=Depends(current_user)):
    if not auth.verify_password(body.current, user["password_hash"]):
        raise ApiError(422, "bad_password", "Wrong password", "Your current password isn’t right.", "current")
    auth.set_password(s.db, user["id"], auth.hash_password(body.new))  # other devices sign out
    r = Response(status_code=204)
    _set_cookie(r, auth.create_session(s.db, user["id"]))
    return r


# --- admin ----------------------------------------------------------------------------

@router.get("/admin/users")
def list_users(s=Depends(svc), admin=Depends(admin_user)):
    users = [{"id": u["id"], "name": u["name"], "email": u["email"], "is_admin": bool(u["is_admin"]),
              "has_deciplus": store.has_credentials(u),
              "state": store.get_state(s.db, "engine_state", None, u["id"])} for u in store.all_users(s.db) if u["password_hash"]]
    invites = [{"code": i["code"], "email": i["email"], "name": i["name"], "expires_at": i["expires_at"]} for i in auth.pending_invites(s.db)]
    return {"users": users, "invites": invites}


@router.post("/admin/invites", status_code=201)
def invite(body: InviteIn, s=Depends(svc), admin=Depends(admin_user)):
    if store.user_by_email(s.db, body.email):
        raise ApiError(409, "exists", "Already a member", "That email already has an account.", "email")
    code = auth.create_invite(s.db, body.email, body.name)
    return {"code": code, "url": f"{settings.PUBLIC_URL}/#/invite/{code}", "email": body.email}


@router.delete("/admin/invites/{code}", status_code=204)
def revoke_invite(code: str, s=Depends(svc), admin=Depends(admin_user)):
    s.db.execute("DELETE FROM invites WHERE code = ? AND used = 0", (code,))
    s.db.commit()
    return Response(status_code=204)


@router.post("/admin/users/{user_id}/reset", status_code=201)
def reset_link(user_id: int, s=Depends(svc), admin=Depends(admin_user)):
    """A one-time link the admin sends to a member who forgot their password. The current one works until the link is used."""
    user = store.get_user(s.db, user_id)
    if user is None or not user["password_hash"]:
        raise ApiError(404, "not_found", "Member not found", "That member doesn’t exist any more.")
    return {"url": f"{settings.PUBLIC_URL}/#/reset/{auth.create_reset(s.db, user)}"}


@router.delete("/admin/users/{user_id}", status_code=204)
def remove_user(user_id: int, s=Depends(svc), admin=Depends(admin_user)):
    if user_id == admin["id"]:
        raise ApiError(422, "invalid", "Can’t remove yourself", "Ask another admin to remove your account.")
    if store.get_user(s.db, user_id) is None:
        raise ApiError(404, "not_found", "Member not found", "That member doesn’t exist any more.")
    store.delete_user(s.db, user_id)
    return Response(status_code=204)

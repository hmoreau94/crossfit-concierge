"""QA mode: the whole app on fake data, for people and agents to click through. No network, no real credentials.

    python -m concierge.qa                 # http://127.0.0.1:8100, throwaway data dir, reset on every start
    python -m concierge.qa --port 8100 --data /tmp/cc-qa

What a tester sees (see docs/QA.md): the recorded Deciplus schedule (tests/fixtures/sessions.json), the recorded BTWB
week (tests/fixtures/btwb_main_week.json), a fixed clock (Tue 2026-12-22 09:00, Europe/Paris, override with --now) and
two seeded accounts. Nothing here ever books (no booker is wired in), cancelling is a fake that changes nothing, and no scheduler runs.
"""
import argparse
import json
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from cryptography.fernet import Fernet

from . import auth, db as dbmod, store, sync
from .main import create_app
from .secretbox import Box
from .services import Services

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures"
MARKER = ".concierge-qa-data"  # only a directory carrying this file may be wiped and reseeded

QA_PW = "qa-password-123"  # throwaway, documented on purpose; the data only exists in the QA directory
ADMIN = ("qa-admin@example.test", "QA Admin")
MEMBER = ("qa-member@example.test", "QA Member")
DEFAULT_NOW = "2026-12-22T09:00:00+01:00"


def _btwb_raw(day: str, days: dict) -> list[dict]:
    return [{"wod_title": e["title"], "workout": {"workout_name": e["name"], "workout_description": e["desc"]}}
            for e in days.get(day, [])]


def prepare_data_dir(path: Path) -> Path:
    path = Path(path)
    if path.exists() and any(path.iterdir()):
        if not (path / MARKER).exists():
            raise SystemExit(f"Refusing to use {path}: it has files but no {MARKER}. QA mode never touches real data.")
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)
    (path / MARKER).write_text("throwaway QA data, safe to delete\n")
    return path


def build_services(data_dir: Path, now: datetime) -> Services:
    sessions = json.loads((FIX / "sessions.json").read_text())
    btwb = json.loads((FIX / "btwb_main_week.json").read_text())
    box = Box(Fernet.generate_key())
    conn = dbmod.connect(data_dir / "qa.db")

    admin = store.create_user(conn, *ADMIN[:1], ADMIN[1], auth.hash_password(QA_PW), True)
    store.set_deciplus(conn, admin["id"], "fake-deciplus@example.test", box.encrypt("not-a-real-password"))
    for weekday, time_ in ((0, "18:00"), (2, "12:15"), (4, "18:00")):
        store.insert_rule(conn, admin["id"], weekday, time_, "CrossFit", None, True)
    store.create_user(conn, MEMBER[0], MEMBER[1], auth.hash_password(QA_PW), False)  # no Deciplus: tests onboarding
    auth.create_invite(conn, "qa-invited@example.test", "QA Invited")

    services = Services(
        db=conn, fetch_sessions=lambda user: sessions, now=lambda: now, box=box,
        cancel_session=lambda user, sid: None,  # fake: "cancels" nothing, so the fixture schedule stays the same for every spec
        verify_login=lambda email, password: None,  # any Deciplus login "works"
        has_credentials=store.has_credentials,
        fetch_wod=lambda day: _btwb_raw(day, btwb),
    )
    # No scheduler runs here, so do the first read-only sync up front: otherwise the app says "can't reach the booking system".
    sync.sync_schedule(services, store.get_user(conn, admin["id"]))
    return services


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--data", default=str(Path(tempfile.gettempdir()) / "crossfit-concierge-qa"))
    ap.add_argument("--now", default=DEFAULT_NOW, help="fixed server clock (ISO, with offset)")
    args = ap.parse_args()

    now = datetime.fromisoformat(args.now).astimezone(ZoneInfo("Europe/Paris"))
    data = prepare_data_dir(Path(args.data))
    app = create_app(build_services(data, now), run_scheduler=False)

    import uvicorn
    print(f"\nQA mode on http://{args.host}:{args.port}  (fake data, clock {now.isoformat()})\n"
          f"  admin  {ADMIN[0]} / {QA_PW}\n  member {MEMBER[0]} / {QA_PW}  (no Deciplus connected)\n"
          f"  invite pending for qa-invited@example.test (see Profile > admin)\n", flush=True)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()

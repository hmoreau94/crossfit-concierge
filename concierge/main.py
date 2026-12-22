"""FastAPI app: JSON API now, the PWA is served from ./web once it exists."""
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import settings, wod
from .timetable import usual_slots

app = FastAPI(title="crossfit-concierge")


@app.get("/api/health")
def health():
    return {"ok": True, "dry_run": settings.DRY_RUN}


@app.get("/api/wod/{day}")
def get_wod(day: date):
    return [b.__dict__ | {"text_metric": wod.to_metric(b.text)} for b in wod.fetch_day(day.isoformat())]


web = Path(__file__).parent.parent / "web"
if web.exists():
    app.mount("/", StaticFiles(directory=web, html=True), name="web")

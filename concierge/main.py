"""FastAPI app factory: JSON API now, the PWA is served from ./web once it exists."""
from pathlib import Path

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import (errors, routes_calendar, routes_health, routes_rules, routes_timetable, routes_wod, routes_week,
               settings)
from .services import Services

ROUTERS = [routes_rules.router, routes_week.router, routes_wod.router, routes_timetable.router,
           routes_calendar.router, routes_health.router]


def create_app(services: Services | None = None, run_scheduler: bool = False) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if run_scheduler:
            from .scheduler_jobs import build_scheduler

            sched = build_scheduler(app.state.services)
            yield
            sched.shutdown(wait=False)
        else:
            yield

    app = FastAPI(title="crossfit-concierge", lifespan=lifespan)
    errors.install(app)
    app.state.services = services or default_services()
    for r in ROUTERS:
        app.include_router(r)
    web = Path(__file__).parent.parent / "web"
    if web.exists():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


def default_services() -> Services:
    from . import db as dbmod
    from .deciplus_source import make_fetcher

    return Services(db=dbmod.connect(settings.DATA_DIR / "concierge.db"), fetch_sessions=make_fetcher())


def app_factory() -> FastAPI:
    """For uvicorn: `uvicorn concierge.main:app_factory --factory --port 8099`."""
    return create_app(run_scheduler=True)

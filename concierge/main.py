"""FastAPI app factory: JSON API now, the PWA is served from ./web once it exists."""
import logging
from pathlib import Path

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from . import (auth, errors, routes_auth, routes_away, routes_calendar, routes_health, routes_rules, routes_timetable, routes_wod, routes_week,
               settings)
from .services import Services

def configure_logging() -> None:
    """The app's own loggers (concierge.*) were left at WARNING, so booking outcomes never reached the add-on Log tab."""
    lg = logging.getLogger("concierge")
    if lg.handlers:
        return  # already set up (tests, reloads): do not print every line twice
    h = logging.StreamHandler()
    h.setFormatter(logging.Formatter("%(levelname)s: %(name)s: %(message)s"))
    lg.addHandler(h)
    lg.setLevel(logging.INFO)
    lg.propagate = False


class WebFiles(StaticFiles):
    """The built PWA. Without these headers phones and Cloudflare guess how long to keep a file, and a release arrives late."""

    async def get_response(self, path, scope):
        r = await super().get_response(path, scope)
        # /assets/ names carry a hash of the content; everything else (page, sw.js, manifest) is checked on every use
        r.headers["cache-control"] = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
        return r


ROUTERS = [routes_auth.router, routes_rules.router, routes_away.router, routes_week.router, routes_wod.router, routes_timetable.router,
           routes_calendar.router, routes_health.router]


def create_app(services: Services | None = None, run_scheduler: bool = False) -> FastAPI:
    log = logging.getLogger("concierge")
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
    code = auth.bootstrap_invite(app.state.services.db)
    if code:  # nobody has an account yet: the first admin invite, shown in the add-on log only
        print(f"FIRST SETUP: open {settings.PUBLIC_URL}/#/invite/{code} to create the admin account (valid 1 h; restart the add-on for a new link)", flush=True)
    for r in ROUTERS:
        app.include_router(r)
    web = Path(__file__).parent.parent / "web"
    if web.exists():
        app.mount("/", WebFiles(directory=web, html=True), name="web")
    return app


def default_services() -> Services:
    from . import db as dbmod
    from .deciplus_cancel import make_canceller
    from .deciplus_source import make_source, verify_login
    from .secretbox import load_box

    box = load_box(settings.DATA_DIR)
    source = make_source(box)
    return Services(db=dbmod.connect(settings.DATA_DIR / "concierge.db"), fetch_sessions=source.fetch, book_session=source.book, cancel_session=make_canceller(box), box=box,
                    verify_login=verify_login, has_credentials=lambda u: bool(u["deciplus_email"] and u["deciplus_secret"]))


def app_factory() -> FastAPI:
    """For uvicorn: `uvicorn concierge.main:app_factory --factory --port 8099`."""
    configure_logging()
    return create_app(run_scheduler=True)

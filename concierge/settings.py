"""Runtime settings, read from environment variables (set by the HA add-on)."""
import json
import os
from pathlib import Path


def _load_dotenv(path: Path) -> None:
    """Load KEY=VALUE lines from a local, git-ignored .env without overriding real environment variables."""
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip("\"'"))




def _load_ha_options(path: Path) -> None:
    """Map Home Assistant app options (/data/options.json) to settings; real environment variables win."""
    if not path.is_file():
        return
    try:
        opts = json.loads(path.read_text())
    except (OSError, ValueError):
        return
    mapping = {
        "dry_run": ("CONCIERGE_DRY_RUN", lambda v: "1" if v else "0"),
        "public_url": ("CONCIERGE_PUBLIC_URL", str),
        "timezone": ("CONCIERGE_TZ", str),
    }
    for key, (env, conv) in mapping.items():
        value = opts.get(key)
        if value not in (None, ""):
            os.environ.setdefault(env, conv(value))


_load_dotenv(Path(os.environ.get("CONCIERGE_ENV_FILE", ".env")))
_load_ha_options(Path(os.environ.get("CONCIERGE_OPTIONS_FILE", "/data/options.json")))

DATA_DIR = Path(os.environ.get("CONCIERGE_DATA", "./data"))
TIMEZONE = os.environ.get("CONCIERGE_TZ", "Europe/Paris")
DECIPLUS_DOMAIN = os.environ.get("DECIPLUS_DOMAIN", "cfmontpellier")
DECIPLUS_ZONE_ID = int(os.environ.get("DECIPLUS_ZONE_ID", "1"))
BTWB_API_URL = os.environ.get("BTWB_API_URL", "https://webwidgets.prod.btwb.com/webwidgets/wods")
# Public widget key of the gym's own website; not a secret.
BTWB_API_KEY = os.environ.get("BTWB_API_KEY", "6ewusmsbqbgasnzu6fhm35r2")
BTWB_TRACK_ID = int(os.environ.get("BTWB_TRACK_ID", "817657"))
# Fails closed: only an explicit "0" books for real. "true", "yes", "" or a typo all stay in dry-run.
DRY_RUN = os.environ.get("CONCIERGE_DRY_RUN", "1").strip() != "0"
HORIZON_DAYS = int(os.environ.get("CONCIERGE_HORIZON_DAYS", "28"))  # how far ahead the schedule is read
MIN_DAYS = int(os.environ.get("CONCIERGE_MIN_DAYS", "3"))  # booking window, days ahead (admin setting)
MAX_DAYS = int(os.environ.get("CONCIERGE_MAX_DAYS", "10"))
STALE_AFTER_MIN = int(os.environ.get("CONCIERGE_STALE_AFTER_MIN", "30"))  # older data is flagged stale
SYNC_EVERY_MIN = int(os.environ.get("CONCIERGE_SYNC_EVERY_MIN", "10"))
MIN_SYNC_GAP_S = int(os.environ.get("CONCIERGE_MIN_SYNC_GAP_S", "60"))  # opening the app never re-reads Deciplus more often than this
OPEN_TICK_GAP_S = 30  # booking-open jobs that fire together share one read per user
RATE_LIMIT_BACKOFF_MIN = 5  # first wait after a 429; doubles per failure in a row, capped at RATE_LIMIT_BACKOFF_MAX_MIN
RATE_LIMIT_BACKOFF_MAX_MIN = 60
DECIPLUS_TOKEN_TTL_S = 6 * 3600  # how long a Deciplus login token is reused before logging in again
PUBLIC_URL = os.environ.get("CONCIERGE_PUBLIC_URL", "http://localhost:8099")

"""Runtime settings, read from environment variables (set by the HA add-on)."""
import os
from pathlib import Path

DATA_DIR = Path(os.environ.get("CONCIERGE_DATA", "./data"))
TIMEZONE = os.environ.get("CONCIERGE_TZ", "Europe/Paris")
DECIPLUS_DOMAIN = os.environ.get("DECIPLUS_DOMAIN", "cfmontpellier")
DECIPLUS_ZONE_ID = int(os.environ.get("DECIPLUS_ZONE_ID", "1"))
BTWB_API_URL = os.environ.get("BTWB_API_URL", "https://webwidgets.prod.btwb.com/webwidgets/wods")
# Public widget key of the gym's own website; not a secret.
BTWB_API_KEY = os.environ.get("BTWB_API_KEY", "6ewusmsbqbgasnzu6fhm35r2")
BTWB_TRACK_ID = int(os.environ.get("BTWB_TRACK_ID", "817657"))
DRY_RUN = os.environ.get("CONCIERGE_DRY_RUN", "1") == "1"  # shadow mode by default: never books

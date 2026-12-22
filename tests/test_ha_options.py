import json
import os

from concierge import settings


def test_ha_options_map_to_env(tmp_path, monkeypatch):
    for k in ("CONCIERGE_DRY_RUN", "CONCIERGE_PUBLIC_URL"):
        monkeypatch.delenv(k, raising=False)
    f = tmp_path / "options.json"
    f.write_text(json.dumps({"dry_run": True, "deciplus_email": "a@b.c", "deciplus_password": "leftover", "public_url": "https://x.example"}))
    settings._load_ha_options(f)
    assert os.environ["CONCIERGE_DRY_RUN"] == "1"
    assert "DECIPLUS_EMAIL" not in os.environ and "DECIPLUS_PASSWORD" not in os.environ  # credentials never come from options
    assert os.environ["CONCIERGE_PUBLIC_URL"] == "https://x.example"
    for k in ("CONCIERGE_DRY_RUN", "CONCIERGE_PUBLIC_URL"):
        monkeypatch.delenv(k, raising=False)


def test_missing_or_broken_options_file_is_ignored(tmp_path):
    settings._load_ha_options(tmp_path / "nope.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json")
    settings._load_ha_options(bad)

"""Cache headers of the served PWA: the page and sw.js are always checked, hashed assets are kept."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from concierge.main import WebFiles


def test_cache_headers(tmp_path):
    (tmp_path / "assets").mkdir()
    for f in ("index.html", "sw.js", "assets/index-abc.js"):
        (tmp_path / f).write_text("x")
    app = FastAPI()
    app.mount("/", WebFiles(directory=tmp_path, html=True))
    c = TestClient(app)
    page = c.get("/")
    assert page.headers["cache-control"] == "no-cache"
    assert c.get("/sw.js").headers["cache-control"] == "no-cache"
    assert "immutable" in c.get("/assets/index-abc.js").headers["cache-control"]
    again = c.get("/", headers={"if-none-match": page.headers["etag"]})
    assert again.status_code == 304 and again.headers["cache-control"] == "no-cache"
    assert c.get("/assets/gone.js").status_code == 404

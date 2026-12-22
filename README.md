# crossfit-concierge

Self-hosted app for a small group of friends at one CrossFit gym: weekly auto-booking on Deciplus, and the WOD (BTWB track 817657) on a phone. Runs as a Home Assistant add-on on a Yellow, behind a Cloudflare tunnel, as an installable PWA.

Status: skeleton. Dry-run is on by default: the engine reports what it would book and never books.

Plan and decisions: see the plan doc in the old repo (`docs/plan-mobile-app-v2.md` on branch `feat/mobile-first-ui-plan`).

```
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest
uvicorn concierge.main:app --port 8099
```

Secrets (Deciplus passwords) are never committed: tests use recorded fixtures only.

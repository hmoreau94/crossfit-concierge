# AGENTS.md

Guide for agents contributing to crossfit-concierge (GitHub `hmoreau94/crossfit-concierge`). Read `README.md` for the product and architecture; this file is the process.

## Layout

- `concierge/`: FastAPI backend, SQLite, APScheduler. SQL migrations in `concierge/migrations/` (plain `.sql`, applied at startup).
- `frontend/`: Svelte 5 + Vite + TypeScript PWA. `npm run build` writes `web/` (git-ignored), which FastAPI serves at `/`.
- `tests/`: pytest, fixtures only (`tests/fixtures/`), no network, no credentials.
- `addon/`: Home Assistant add-on: `config.yaml` (version, options), `CHANGELOG.md`, `DOCS.md`. `repository.yaml` makes the repo an add-on repository.
- `Dockerfile`: builds the PWA, then the API image. The container starts as root only to `chown` `/data` (`docker-entrypoint.sh`), then drops to the `app` user with `setpriv`. `docs/`: plan and mock-up.

The app books for real (there is no dry-run mode any more). The only Deciplus writes are login, the booking calls (engine only) and the away-dates cancel; QA mode and the tests wire in no booker, so they never book. Never commit credentials or user data; Deciplus passwords are stored encrypted only.

## Run and test

```
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest -q                                   # backend
cd frontend && npm ci
npm run check                               # svelte-check
npm run build                               # vite build
npm run dev                                 # :5173, proxies /api to :8099
uvicorn concierge.main:app_factory --factory --port 8099
```

CI (`.github/workflows/ci.yml`) runs on pull requests and pushes to `main`:
- `test`: Python 3.12, `pip install -e ".[dev]"`, `pytest -q`.
- `frontend`: Node 22, `npm ci`, `npm run check`, `npm run build`.
- `e2e`: Playwright smoke tests (`frontend/e2e/`) against QA mode: every screen and sheet must take real taps (`sheets`, `screens`, `account` specs).
- `image`: needs all three, and **only runs on `main`** (`if: github.ref == 'refs/heads/main'`). Builds linux/arm64 + amd64 and pushes `ghcr.io/hmoreau94/crossfit-concierge` tagged `latest`, the commit SHA and the add-on version read from `addon/config.yaml`.

Run the same checks locally before pushing.

## QA mode

`python -m concierge.qa` runs the app on fixtures with seeded logins and a fixed clock (see `docs/QA.md`). Use it for any UI or API check; `cd frontend && npm run e2e` runs the Playwright smoke tests on it (needs `npm run build` first, `npx playwright install chromium` once, `E2E_PYTHON` if `python` is not the venv). Add a spec to `frontend/e2e/` when you add a sheet or a screen; never QA against real credentials or the production data.

## Git workflow

- Never push to `main`. Always: branch, commit, push, PR.
- Use the `git` CLI to push and `gh` to open PRs (`gh pr create`). The GitHub MCP connector has no write access here (403 "Resource not accessible by integration"): never use it to push or create PRs.
- Watch checks with `gh pr checks --watch`.
- Before asking the user to merge, run a review and a QA on the PR, every time, and report both results in the same message:
  - **Code review**: read the full diff (`gh pr diff`) as a reviewer would, or hand it to a separate review agent with the diff and the task. Look for regressions, CSS class or name collisions, missed edge cases, leftover debug code and missing tests. Fix what it finds on the branch and say what you changed.
  - **QA**: run `pytest -q`, `npm run check` and `npm run build`. For any UI change, render the affected screens (`prototype` skill, real data where possible) and check them on every screen the changed CSS can reach, not just the one you edited. Say plainly what you could not check, such as a real phone.
  - Never skip these because the change is small. A shared CSS class name broke My classes in #17 for exactly that reason.
- Merge only after the review and QA above are done and the user says so: `gh pr merge --squash --delete-branch`. History is squash-merged, one commit per PR, title ending with the PR number.
- Use a separate branch or worktree if the main checkout has someone else's uncommitted work; don't touch files outside your task.

## Commit and PR titles

Conventional style, lower case, no trailing period, PR number appended by the squash: `feat(frontend): ...`, `fix(timetable): ...`, `ci: ...`, `docs: ...`, `feat(api): ...`, `chore: release 0.3.0 (#15)`. (Some older commits are plain sentences, e.g. "Fade content under tab bar ... (#16)"; prefer the conventional form.)

## Versioning and release

The version lives in two files that must match:
- `addon/config.yaml`: `version: "X.Y.Z"` (quoted). The CI image tag is read from here.
- `pyproject.toml`: `version = "X.Y.Z"`.

`frontend/package.json` (0.1.0) is not the app version; leave it.

Home Assistant only offers an update when the add-on version changes. So any user-visible change that should reach the add-on needs a bump. Pure docs, tests or CI changes don't.

Release commit convention (see #15, `chore: release 0.3.0`): a dedicated PR titled `chore: release X.Y.Z` that touches exactly three files: `addon/config.yaml`, `pyproject.toml` and a new top section in `addon/CHANGELOG.md` (`## X.Y.Z`, newest first, bullets starting `New:`, `Better:` or `Fix:`, written for gym members, not developers). Feature PRs do not bump the version; batch them into a release PR. Note that #16 landed after 0.3.0 without a bump, so it has not reached the add-on yet.

## Shipping to Home Assistant

The sequence is strict:
1. PR opened, CI green (`test` and `frontend`; `image` is skipped on PRs).
2. User approves, merge to `main`.
3. The push to `main` starts a CI run including `image`. Wait for it: `gh run watch` (find it with `gh run list --branch main --limit 1`). Confirm `image` succeeded.
4. Only then update the add-on in Home Assistant.

Never tell the user to update the add-on before the `image` run has succeeded: the new image tag would not exist yet.

## Conventions and gotchas

- Dependencies: Python in `pyproject.toml` (`dev` extra for tests); frontend via `package-lock.json` (use `npm ci`; commit lock changes with `package.json`).
- New DB changes: add the next numbered migration (`0004_...sql`); never edit an applied one. `pyproject.toml` already packages `migrations/*.sql`.
- API errors always use `{"error": {"code","title","message","field","state"}}`.
- Tests inject a fake clock and fetchers through `concierge/services.py`; don't hit the network.
- PWA, iOS is the reference platform (3 of 4 users on iPhone):
  - `frontend/index.html` has `viewport-fit=cover`, light and dark `theme-color` metas (`#eef1f8` / `#0d0e12`) and `apple-mobile-web-app-status-bar-style` = `black-translucent` (page extends under the status bar).
  - Respect safe areas with `env(safe-area-inset-top/bottom)` in `frontend/src/app.css` (header, tab bar, sheets, toast). Check new fixed or absolute UI against them.
  - `frontend/public/sw.js` caches the app shell and API reads; there is no `skipWaiting` on install, the page offers an "Update" prompt. If you change cached shell assets, bump the cache names (`shell-v1`, `data-v3`; the data name also lives in `frontend/src/lib/sw.ts`). Account-specific API paths must stay in `NEVER_CACHE`: the cache key is the URL only, so one phone with two accounts would otherwise see the wrong data.
  - Keep accessibility: focus in sheets, aria labels, contrast.
- `web/`, `data/`, `.env`, `*.db` are git-ignored; don't commit them. `crossfit_concierge.egg-info/` is a tracked build artifact: don't edit it by hand.

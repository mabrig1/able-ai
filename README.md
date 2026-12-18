# AccessUA Nigeria v3 — Inclusive Tech & Universal Access Analytics

A full-stack research workspace for disability-inclusive ICT access analysis in Nigeria (Nigeria DHS, World Bank Disability Data Hub, NBS NLSS microdata), plus a facility readiness auditing tool for **Nsukka / Enugu State**.

## What's new in v3

| Area | v2 | v3 |
| :--- | :--- | :--- |
| Disability classification | Fixed "some difficulty" (code ≥ 2) cut-off | Washington Group **DISABILITY1–4** identifiers, **DISABILITY3 by default** (the WG-recommended cut-off for international comparison), or the dataset's own flag; switchable live |
| Statistics | Point estimates only | 95% Wilson CIs, gap and odds-ratio CIs, chi-square p-values, small-sample (n < 30) warnings, no SciPy needed |
| Disaggregation | — | PWD vs non-PWD by sex, age group, wealth quintile, residence or zone |
| CSV upload | One bad row rejected the whole file | Invalid rows skipped and reported row by row; accepts `yes/no`, `Female/Male`; WG codes checked to be 1–4 |
| Parity calculator | Gap, DPI, OR | Adds CIs and a significance test when sample sizes are given |
| Facility audits | Equal weights, create/delete | Weighted pillars, pillar-specific action plans, edit, search, tier filter, summary stats, radar chart, JSON export |
| Notes | Create/delete | Edit, search, category filter |
| Frontend | Tailwind/Chart.js/Fonts from CDNs | **No CDN**: compiled CSS and vendored Chart.js, so it works offline or on a campus LAN |
| Accessibility | — | Chart data tables, keyboard-reachable upload, arrow-key tabs, shortcuts no longer hijack Ctrl+D, saved preferences, reduced-motion support, help dialog (`?`) |
| Data | — | Existing v2 SQLite databases are migrated in place; WAL mode |
| Ops | — | API split into routers, env config, non-root Docker image with healthcheck, GitHub Actions CI, 28 tests |

## Architecture

```text
backend/
  main.py                 FastAPI app: routers + static frontend
  config.py               Environment settings (DB path, CORS, upload limit)
  database.py             SQLite schema, WAL, in-place v2 → v3 migration
  schemas.py              Pydantic v2 request/response models
  seed.py                 Baseline benchmarks, dataset catalog, Nsukka presets
  routers/                analytics.py · notes.py · audits.py
  services/
    analytics_service.py  CSV validation, WG identifiers, overview, disaggregation, parity
    audits_service.py     Weighted readiness scoring, action plans, audit CRUD/exports
    notes_service.py      Research notes CRUD + search
    stats.py              Wilson CI, 2×2 gap / odds ratio / chi-square
  tests/                  pytest suite (services + HTTP API)
frontend/
  index.html              WCAG 2.1 AA single-page app
  css/tailwind.src.css    Tailwind source → css/app.css (compiled, committed)
  css/styles.css          Font scaling, high-contrast, focus rings, reduced motion
  js/api.js               REST client with offline fallback
  js/app.js               UI controller, charts, CRUD
  vendor/                 Chart.js (vendored, no CDN)
dist/accessua_standalone.html   Single-file offline build
scripts/                  vendor.js · build_standalone.py
data/sample_microdata.csv 150-row harmonised sample across all 6 zones
```

## Quick start

```bash
./run.sh
```

On Windows run `run.bat`. Or manually:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Open `http://127.0.0.1:8000` (app) and `http://127.0.0.1:8000/docs` (OpenAPI).

With Docker:

```bash
docker compose up --build
```

No server at all? Open `dist/accessua_standalone.html` in a browser. It runs on bundled benchmarks and keeps notes and audits in the browser, and connects to `http://127.0.0.1:8000` automatically when a backend is running.

### Configuration

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `ACCESSUA_DB_PATH` | `data/accessua.db` | SQLite file location |
| `ACCESSUA_CORS_ORIGINS` | `*` | Comma-separated allowed origins (credentials are only allowed with explicit origins) |
| `ACCESSUA_MAX_UPLOAD_MB` | `15` | CSV upload size limit |

## Washington Group disability identifiers

Each WG-SS domain (seeing, hearing, mobility, cognition, communicating, self-care) is coded 1 = no difficulty, 2 = some difficulty, 3 = a lot of difficulty, 4 = cannot do at all.

| Key | Definition |
| :--- | :--- |
| `d1` | Any domain ≥ 2 |
| `d2` | Two or more domains ≥ 2, or any domain ≥ 3 |
| `d3` (default) | Any domain ≥ 3, the WG-recommended identifier |
| `d4` | Any domain = 4 |
| `source` | The uploaded `wgss_any_difficulty` column |

Recode WG missing values (7/8/9) before upload; such rows are skipped and listed in the validation report. `GET /api/datasets/export` returns the active microdata with all four derived flags for use in Stata/R.

## REST API

All analytics endpoints accept `?identifier=d1|d2|d3|d4|source`.

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check, version, data mode, record count |
| `GET` | `/api/analytics/overview` | KPIs (with CIs), WG domain breakdown with non-PWD reference, zone metrics |
| `GET` | `/api/analytics/identifiers` | Available WG identifiers |
| `GET` | `/api/analytics/disaggregation` | `indicator=mobile|internet|computer`, `group_by=sex|age_group|wealth_quintile|lga_type|zone` |
| `POST` | `/api/analytics/parity` | Gap, DPI, odds ratio; add `n_pwd`, `n_non_pwd` for CIs and p-value |
| `GET` | `/api/datasets/catalog` | Secondary data sources with links |
| `GET` | `/api/datasets/template` | 19-column CSV template |
| `POST` | `/api/datasets/upload` | Validate and ingest a CSV; returns a `validation` report |
| `GET` | `/api/datasets/export` | Active microdata + derived WG flags |
| `POST` | `/api/datasets/load-sample` | Load the bundled 150-row sample |
| `POST` | `/api/datasets/reset` | Back to national benchmarks |
| `GET` / `POST` | `/api/notes` | List (`q`, `category`) / create notes |
| `GET` / `PUT` / `DELETE` | `/api/notes/{id}` | Read / update / delete a note |
| `GET` | `/api/presets` | Nsukka / Enugu reference facilities |
| `POST` | `/api/audits/simulate` | Score pillars (optional `weights`) → tier, recommendation, action plan |
| `GET` / `POST` | `/api/audits` | List (`q`, `tier`) / create audits |
| `GET` | `/api/audits/summary` | Count, mean score, tier mix, pillar means |
| `GET` / `PUT` / `DELETE` | `/api/audits/{id}` | Read / update (re-scored) / delete |
| `GET` | `/api/audits/{id}/report` | Text report with action plan |
| `GET` | `/api/audits/export/csv` · `/json` | Full audit log |

## Development

```bash
pip install -r backend/requirements-dev.txt
pytest backend/tests -q
```

Frontend assets are compiled and committed, so running the app needs no Node.js. After changing `index.html`, `app.js` or `tailwind.src.css`:

```bash
npm ci
npm run build
```

This vendors Chart.js, rebuilds `frontend/css/app.css` and regenerates `dist/accessua_standalone.html`. CI fails if the committed build is out of date.

## Notes on the data

The baseline benchmarks shown before any upload are indicative figures for demonstration, and `data/sample_microdata.csv` is synthetic. Use real DHS / NLSS / WB DDH microdata (with survey weights in your own models) for publishable estimates. The disaggregation view flags subgroups with fewer than 30 PWD respondents; treat those rates as unstable.

## Related open-source work

Reviewed while planning v3, for ideas only (no code copied):

- `agingandclimate/Aging-and-disability`: constructing WG disability measures in R, with age/sex composition and territorial distribution. This informed the WG identifiers and disaggregation.
- `yashpatadiya1724-cmyk/sugamya-bharat`: a public facility accessibility audit and benchmark platform. This informed the audit summary and benchmarking.
- `sasikums/India_Disability`: an R-Shiny census disability dashboard.

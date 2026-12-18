# AccessUA Nigeria — Full-Stack Inclusive Tech & Universal Access Analytics

Full-stack research analytics workspace and Universal Access facility auditing tool tailored for secondary microdata analysis (Nigeria DHS, World Bank Disability Data Hub, NBS NLSS) and local institutional readiness modeling in **Nsukka / Enugu State, Nigeria**.

---

## Architecture Overview

```text
accessua-nigeria-fullstack/
├── backend/
│   ├── main.py                     # FastAPI REST server + static frontend SPA host
│   ├── database.py                 # SQLite3 connection manager & schema initialization
│   ├── schemas.py                  # Pydantic v2 request/response models
│   ├── seed.py                     # Baseline macro-benchmarks & Nsukka facility presets
│   ├── requirements.txt            # Python backend dependencies
│   ├── services/
│   │   ├── analytics_service.py    # CSV microdata parser, WG-SS domain & regional aggregation, DPI/Odds Ratio
│   │   ├── audits_service.py       # Nsukka/Enugu facility readiness simulator & SQLite audit log CRUD
│   │   └── notes_service.py        # Research notes & econometric hypotheses CRUD
│   └── tests/
│       └── test_backend.py         # Automated integration tests
├── frontend/
│   ├── index.html                  # WCAG 2.1 AA responsive SPA (Tailwind CSS + Chart.js)
│   ├── css/styles.css              # Font-scaling variables, high-contrast overrides, visible focus rings
│   └── js/
│       ├── api.js                  # REST API client with automatic health check & offline fallback
│       └── app.js                  # UI controller, Chart.js rendering, CSV upload, Notes & Audits CRUD
├── data/
│   └── sample_microdata.csv        # 150-row harmonized Nigeria microdata sample across all 6 zones
├── Dockerfile
├── docker-compose.yml
├── run.sh                          # Linux / macOS quick-start launcher
└── run.bat                         # Windows quick-start launcher
```

---

## Quick Start

### Option 1: One-Command Local Launch (macOS / Linux)
```bash
./run.sh
```

### Option 2: Windows Launch
```bat
run.bat
```

### Option 3: Manual Python Setup
```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

Then open:
- **Web Application:** `http://127.0.0.1:8000`
- **Swagger / OpenAPI Docs:** `http://127.0.0.1:8000/docs`

### Option 4: Docker Compose
```bash
docker compose up --build
```

---

## REST API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Service health check and active SQLite microdata record count |
| `GET` | `/api/analytics/overview` | Returns active KPIs, 6 WG-SS domain breakdowns (`all`, `urban`, `rural`), and 6 geopolitical zone metrics |
| `POST` | `/api/analytics/parity` | Computes Absolute Gap (pp), Digital Parity Index (DPI), Odds Ratio, and policy interpretation |
| `GET` | `/api/datasets/catalog` | Lists verified secondary microdata sources & core disability/ICT variables |
| `GET` | `/api/datasets/template` | Downloads the 19-column harmonized CSV merge template |
| `POST` | `/api/datasets/upload` | Validates & ingests a harmonized CSV into SQLite and recomputes all charts/KPIs |
| `POST` | `/api/datasets/load-sample` | Loads the bundled 150-row `data/sample_microdata.csv` dataset into SQLite |
| `POST` | `/api/datasets/reset` | Clears custom microdata and restores national macro-benchmarks |
| `GET` | `/api/notes` | Lists saved research notes and econometric hypotheses |
| `POST` | `/api/notes` | Creates a categorized research note (`Stata/R Syntax`, `Hypothesis`, `Fieldwork`, `Policy`) |
| `PUT` | `/api/notes/{id}` | Updates an existing research note |
| `DELETE` | `/api/notes/{id}` | Deletes a research note |
| `GET` | `/api/presets` | Returns Nsukka / Enugu reference facility presets |
| `POST` | `/api/audits/simulate` | Evaluates 4 accessibility pillars and returns composite score + priority recommendation |
| `GET` | `/api/audits` | Lists recorded Nsukka / Enugu facility audits |
| `POST` | `/api/audits` | Saves a new facility readiness audit to SQLite |
| `GET` | `/api/audits/{id}/report` | Downloads a formatted `.txt` summary report for a specific audit |
| `GET` | `/api/audits/export/csv` | Exports the complete facility audit log as `.csv` |
| `DELETE` | `/api/audits/{id}` | Deletes a recorded facility audit |

---

## Running Tests

```bash
pytest backend/tests/test_backend.py -v
```

---

## WCAG 2.1 AA Accessibility Features
- **Dynamic Font Scaling:** `A-`, `A`, `A+` controls scaling root CSS `--base-font-size` (`13px`–`22px`).
- **High-Contrast Mode:** Yellow/Cyan on pure black (`#000000` / `#FFFF00` / `#00FFFF`) across cards and Chart.js datasets (`H` key).
- **Dark / Light Theme:** Instant toggle with adaptive chart palettes (`D` key).
- **Keyboard Navigation:** Skip-to-main-content link, visible `:focus-visible` outlines, ARIA tablist/tabpanel semantics, and `1`–`3` tab hotkeys.

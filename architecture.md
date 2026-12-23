# System Architecture — Early-Career & Global Tech Job Aggregator

This document describes the end-to-end architecture of the job-scraping platform, covering the ingestion runners, ATS adapters, Universal Workday subsystem, central normalization/filtering pipeline, MongoDB persistence, Telegram alerting, scheduling, and React dashboard.

---

## 1. High-Level System Architecture

```text
+-----------------------------------------------------------------------------------+
|                                Orchestration Layer                                |
|  - GitHub Actions (.github/workflows/scrape.yml) -> daily 07:00 UTC `test.py`     |
|  - Flask API (backend/app.py) -> `/`, `/jobs`, `/scrape` + scheduler thread       |
|  - Background Scheduler (backend/scheduler.py) -> 06:30 validate, 07:00 full,     |
|    19:00 Workday refresh (protected by MongoDB lease locks)                       |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                            Master Runner (backend/test.py)                        |
|                                                                                   |
|  1. Custom Scrapers          2. Configured ATS Adapters    3. Universal Workday   |
|  (backend/scrapers/*.py)     (backend/adapters/*.py)       (scrapers/workday/)    |
|  - ~58 company-specific      - Greenhouse, Lever, Kula,    - Registry-driven      |
|    scrapers + Amazon           SuccessFactors, LinkedIn      (`workday_companies`) |
|  - India-only scope          - India-only scope            - India + Global scope |
+-----------------------------------------+-----------------------------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                     Central Pipeline (backend/pipeline.py)                        |
|                                                                                   |
|  normalizer.py (normalize_job_dict)                                               |
|       -> filters.py (evaluate_job: geography_mode + track + exclusions)           |
|       -> company_domains.py (get_company_domain)                                  |
|       -> db.py (jobs_collection.update_one(..., upsert=True))                     |
|       -> PipelineMetrics (tracks fetched/qualified/saved/new_jobs + defers alerts)|
+-----------------------------------------+-----------------------------------------+
                                          |
                    +---------------------+---------------------+
                    v                                           v
+---------------------------------------+   +---------------------------------------+
|       MongoDB (`job_scraper_db`)      |   |    Telegram Notifier (notifier.py)    |
|  - `jobs`                             |   |  - `send_grouped_telegram_digest()`   |
|  - `workday_companies`                |   |  - Groups new jobs by company domain  |
|  - `scraper_runs`                     |   |  - Expandable HTML blockquotes +      |
|  - `scheduler_locks`                  |   |    quick-filter inline keyboards      |
+-------------------+-------------------+   +---------------------------------------+
                    |
                    v
+-----------------------------------------------------------------------------------+
|                        Frontend Dashboard (frontend/)                             |
|  - React 19 + Vite (`frontend/src/App.jsx`, `frontend/src/components/`)           |
|  - Consumes `GET /jobs` from Flask API (`backend/app.py`)                         |
+-----------------------------------------------------------------------------------+
```

---

## 2. Core Platform Components (`backend/`)

### 2.1 API & Scheduling
- **[backend/app.py](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/backend/app.py)**: Flask application with CORS enabled. On startup it calls `ensure_indexes()` and spawns the background scheduler thread (`start_scheduler_thread()`). Exposes:
  - `GET /` — health check
  - `GET /jobs` — returns all job documents from `job_scraper_db.jobs` (excluding `_id`)
  - `GET/POST /scrape` — triggers `run_scrapers()` asynchronously in a daemon thread
- **[backend/scheduler.py](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/backend/scheduler.py)**: Uses `schedule` with MongoDB lease locks (`acquire_execution_lock` / `release_execution_lock`) to prevent overlapping runs:
  - `06:30`: `verify_pending_workday_companies()` — validates `PENDING` Workday candidates.
  - `07:00`: `run_scrapers()` — acquires `full_scraper` + `workday_scraper` locks and executes `run_all_scrapers()`.
  - `19:00`: `run_workday_only()` — acquires `workday_scraper` lock and refreshes active Workday portals.
- **[.github/workflows/scrape.yml](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/.github/workflows/scrape.yml)**: Runs `python test.py` daily at `07:00 UTC` (or on manual dispatch) with Playwright Chromium installed.

### 2.2 Master Runner & Scraper Tiers
**[backend/test.py](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/backend/test.py)** (`run_all_scrapers()`) orchestrates three ingestion tiers with per-scraper failure isolation:
1. **Custom Company Scrapers (`backend/scrapers/*.py`)**: Company-specific integrations (e.g., Flipkart, Swiggy, Amazon, Google, Microsoft, Adobe, Atlassian, etc.).
2. **Legacy/Standard ATS Adapters (`backend/adapters/*.py`)**: Configured via `COMPANIES` in [backend/companies.py](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/backend/companies.py) for `greenhouse`, `lever`, `kula`, `successfactors`, and `linkedin_guest`. (`provider == "workday"` entries are skipped here and handled by Tier 3; [backend/adapters/workday.py](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/backend/adapters/workday.py) remains as a compatibility shim for `scrape_workday_instance()`).
3. **Universal Workday Registry (`backend/scrapers/workday/`)**: Dynamically loads verified `ACTIVE` Workday portals from MongoDB `workday_companies` and runs `run_workday_scrapers()` concurrently (`ThreadPoolExecutor(max_workers=2)`).

### 2.3 Central Processing Pipeline
- **[backend/normalizer.py](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/backend/normalizer.py)**: Standardizes raw scraper dicts into a uniform shape, parses experience strings (`min_exp`, `max_exp`), infers `country` from India or canonical country aliases, and passes through optional Workday metadata (`work_site`, `employment_type`, `role_tier`, `experience_level`, `experience_source`, `experience_confidence`, `ats_tenant`, `ats_career_site`, `source_job_url`, `prevalidated_track`, `last_seen_run_id`).
- **[backend/filters.py](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/backend/filters.py)**: Central qualification engine (`evaluate_job()`):
  - **Geography Gate**: Defaults to `INDIA` (`is_india_location()`) so all custom and non-Workday ATS scrapers remain India-only. Workday passes explicit `geography_mode` (`INDIA`, `SELECTED`, `GLOBAL`, `GLOBAL_WITH_UNKNOWN`) and `include_unknown_locations`.
  - **Exclusion Gate**: Rejects management/non-engineering titles (`manager`, `director`, `recruiter`, `sales`, `finance`, etc.).
  - **Track Gate**: Matches normalized titles against `TECHNICAL_TRACKS` (or accepts Workday's `prevalidated_track` for specialized categories like Embedded/Security).
- **[backend/pipeline.py](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/backend/pipeline.py)**: `process_single_job()` runs normalization -> filtering -> domain enrichment ([backend/company_domains.py](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/backend/company_domains.py)) -> MongoDB upsert keyed on `{"company": ..., "job_id": ...}` with `$setOnInsert: {"first_seen_at": now_utc}`, `last_seen_at`, `status: "ACTIVE"`, and `missed_complete_runs: 0`.
- **[backend/notifier.py](file:///c:/Users/PRATHAM/OneDrive/Desktop/projects/test/backend/notifier.py)**: Collects `new_job_docs` (`upserted_id is not None`) across all scrapers and sends a chunked, domain-grouped Telegram digest (`send_grouped_telegram_digest()`) with expandable per-company blocks and quick-filter inline buttons.

---

## 3. Universal Workday Subsystem (`backend/scrapers/workday/`)

```text
Discovery (url_parser.py, company_discovery.py)
   └─ Registers candidates as `PENDING`
        │
        ▼
Validation (validator.py)
   └─ Checks robots.txt + 1-item CXS probe -> `ACTIVE` | `BLOCKED` | `INVALID` | `PENDING` (transient)
        │
        ▼
Registry (registry/store.py + companies.json)
   └─ `load_active_workday_companies()` returns only `status == "ACTIVE"` & `verified_at != None`
        │
        ▼
Execution (index.py -> scraper.py -> client.py)
   ├─ Fail-closed robots.txt check on both listing & detail paths
   ├─ Tenacity retries on 5xx/network; 403/429 trips tenant `BLOCKED` circuit breaker
   ├─ Pagination completeness tracking (2,000-result cap & exhaustive coverage checks)
   ├─ Local title matching (`title_matcher.py`) before per-job detail fetch
   ├─ Range-aware experience (`experience_classifier.py`) & location normalization
   └─ Conservative expiration (`expire_stale_jobs`) after 2 consecutive verified complete misses
```

Key design safeguards:
- **Tenant-Scoped `job_id`**: `workday:{tenant}:{verified_jobReqId_or_externalPath}` prevents cross-tenant collisions and avoids unstable `bulletFields` fallbacks.
- **Role Tiers**: Separates `CORE_SWE` (SWE/SDE/Backend/Frontend/Fullstack/Platform/Cloud/DevOps) from `EXTENDED_ENGINEERING` (AI/ML, Data, SDET, Security, Embedded).
- **Experience Provenance**: Tracks `experience_source` (`TITLE`, `DESCRIPTION_RANGE`, `DESCRIPTION_KEYWORD`, `DEFAULT`) and `experience_confidence`, defaulting unknown experience to `"UNKNOWN"`.
- **Fail-Closed Lease Locks (`locks.py`)**: Prevents concurrent scheduled Workday runs and fails closed if MongoDB is unreachable.

---

## 4. Database Schema & Indexes (`backend/db.py`)

Database: `job_scraper_db`

| Collection | Purpose | Indexes |
|---|---|---|
| `jobs` | Unified job listings from custom, ATS, and Workday scrapers | Unique `(company, job_id)`; `(company, last_seen_run_id)` |
| `workday_companies` | Discovered & verified Workday portals with status lifecycle | Unique `(career_url)` |
| `scraper_runs` | Per-company Workday execution telemetry & pagination metadata | `(source, company, started_at DESC)` |
| `scheduler_locks` | Distributed lease locks (`full_scraper`, `workday_scraper`) | Unique `(task)` |

`ensure_indexes()` deduplicates any pre-existing conflicts before creating unique indexes.

---

## 5. Frontend & Testing

- **Frontend (`frontend/`)**: React 19 + Vite single-page application (`frontend/src/App.jsx` and `frontend/src/components/`) that fetches `GET /jobs` from the Flask backend and renders the unified job discovery dashboard.
- **Automated Tests (`backend/tests/`)**: `pytest` suite using mocked HTTP and stubbed MongoDB (`tests/test_filters.py`, `tests/test_normalizer.py`, `tests/test_notifier.py`, `tests/test_pipeline.py`, `tests/test_scrapers_filtering.py`, and `tests/workday/`).

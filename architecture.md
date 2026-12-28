# System Architecture — Early-Career & Global Tech Job Aggregator

This document describes the end-to-end architecture of the job-scraping platform, covering the ingestion runners, ATS adapters, Universal Workday subsystem, central normalization/filtering pipeline, MongoDB persistence, Telegram alerting, scheduling, and React dashboard.

---

## Startup board onboarding

The [startup registry](backend/companies.py) adds one row per company. The runner sends public boards through [shared readers](backend/adapters/boards.py) with four concurrent workers, individual metrics and deferred alerts. Existing Workday discovery and custom fallbacks run separately. The [verification snapshot](docs/startup-boards.csv) includes one example link per company. Counts change as roles open and close.

From the backend directory, run these read-only checks with the project Python environment.

```sh
python verify_boards.py
python verify_boards.py Plane "Pocket FM"
python verify_boards.py Secfix --url https://jobs.ashbyhq.com/secfix --remote-only
```

The last command detects the provider and board from a direct public ATS link. Check the employer on the example listing before adding a row to `STARTUP_BOARDS`. Keep board capitalization intact. The command returns a nonzero exit code on errors or zero geographically eligible listings. It never writes to MongoDB or sends alerts.

- `INDIA_OR_REMOTE` accepts India locations and eligible remote listings.
- `REMOTE_FROM_INDIA` also requires remote evidence. A plain remote or APAC label is insufficient. Unverified listings are excluded before persistence.
- The dashboard uses startup tags and eligibility metadata on newly processed jobs. Existing records without this metadata remain visible in the unfiltered feed.
- The verifier checks for shared posting links across the selected boards. Run it without arguments to cover the full startup registry. The registry rejects duplicate normalized company names and repeated provider/board pairs. Tests compare startup names against legacy custom and Workday sources.
- The CSV counts explicit internship, trainee, fresher and entry-level signals in titles or employment type under `early_career`. The `early_technical` column counts the subset that passes the technical filter. Example links prioritize that subset.
- Technical counts include all seniority levels. Geographic matching is a heuristic. Review employment and residency terms on the posting.
- Keep the company name and job ID stable when migrating providers to avoid duplicate alerts.

## 1. Current system architecture

The Python backend runs scraping as a batch job. Flask serves the stored results independently. Solid arrows show execution or data flow. Dotted arrows indicate supporting data or optional paths.

```mermaid
flowchart TB
    GH["GitHub Actions · 07:00 UTC or manual"] -->|python test.py| LOCK
    API["Flask · /scrape"] --> LOCK
    SCH["Optional scheduler"] --> LOCK["Coordinator · MongoDB leases"]
    LOCK -->|Full run| RUN["run_all_scrapers · backend/test.py"]
    LOCK -. Workday refresh .-> WD
    RUN -. Run metrics .-> LOG[("scraper_runs + source_health")]
    subgraph Sources["Ingestion stages in execution order"]
        C["1 · Custom scrapers<br/>56 runner entries"]
        A["2 · Configured sources<br/>118 public boards · 4 workers<br/>8 other ATS entries · sequential"]
        WD["3 · Workday<br/>Active registry · separate pool"]
    end
    RUN --> C
    RUN --> A
    RUN --> WD
    REG["companies.py<br/>100 startup boards included"] -.-> A
    DBW[("workday_companies")] -.-> WD
    C --> P
    A --> P
    WD --> P
    P["Shared pipeline<br/>Normalize → filter → enrich"] -->|Upsert by company and job ID| J[("MongoDB · jobs")]
    J -->|Read| F["Flask · GET /jobs"] --> UI["React dashboard"]
    J -->|New inserts only| M["Run metrics · new jobs"]
    M --> O[("notification_outbox")] --> T["Telegram digest"]
    SCH -. Retry every 5 minutes .-> O
    classDef main fill:#dbeafe,stroke:#2563eb,color:#172554
    classDef store fill:#ccfbf1,stroke:#0d9488,color:#134e4a
    classDef output fill:#fef3c7,stroke:#d97706,color:#78350f
    class RUN,P main
    class LOG,DBW,J,O store
    class UI,T output
```

The source counts describe runner entries, not unique employers. The full run completes each stage before starting the next. The optional scheduler also validates pending Workday boards. The CLI, Flask and scheduled runs share the coordinator leases. Source health snapshots appear in `GET /admin/sources`. Configure `ADMIN_API_TOKEN` to restrict access. The runner queues and attempts digest delivery after scraping.

### Read-only board verification

```mermaid
flowchart LR
    R["Registry or direct ATS URL"] --> V["verify_boards.py"]
    V --> B["Shared readers"]
    B --> E["Location, role and early-career checks"]
    E --> D["Cross-board link check"]
    D --> CSV["CSV report on stdout"]
```

Verification runs separately and does not write jobs or send alerts. The early-career counts describe explicit signals in the postings. Production filtering accepts technical jobs across seniority levels.

---

## 2. Core Platform Components (`backend/`)

### 2.1 API & Scheduling
- **[backend/app.py](backend/app.py)**: Flask application with CORS enabled. On startup it calls `ensure_indexes()` and, only when `SCHEDULER_ENABLED` is enabled, starts the background scheduler thread (`start_scheduler_thread()`). Exposes:
  - `GET /` — health check
  - `GET /jobs` — returns an array without query parameters, or paginated results when query controls are supplied
  - `GET/POST /scrape` — acquires leases and runs a full scrape asynchronously. Bearer authentication applies when `ADMIN_API_TOKEN` is configured
- **[backend/scheduler.py](backend/scheduler.py)**: Uses `schedule` with MongoDB lease locks (`acquire_execution_lock` / `release_execution_lock`) to prevent overlapping runs:
  - `06:30`: `verify_pending_workday_companies()` — validates `PENDING` Workday candidates.
  - `07:00`: `run_scrapers()` — acquires `full_scraper` + `workday_scraper` locks and executes `run_all_scrapers()`.
  - `19:00`: `run_workday_only()` — acquires `workday_scraper` lock and refreshes active Workday portals.
- **[.github/workflows/scrape.yml](.github/workflows/scrape.yml)**: Runs `python test.py` daily at `07:00 UTC` (or on manual dispatch) with Playwright Chromium installed.

### 2.2 Master Runner & Scraper Tiers
**[backend/test.py](backend/test.py)** (`run_all_scrapers()`) orchestrates three ingestion tiers with per-scraper failure isolation:
1. **Custom Company Scrapers (`backend/scrapers/*.py`)**: Company-specific integrations (e.g., Flipkart, Swiggy, Amazon, Google, Microsoft, Adobe, Atlassian, etc.).
2. **Legacy/Standard ATS Adapters (`backend/adapters/*.py`)**: Configured via `COMPANIES` in [backend/companies.py](backend/companies.py) for `ashby`, `greenhouse`, `lever`, `smartrecruiters`, `kula`, `successfactors`, and `linkedin_guest`. (`provider == "workday"` entries are skipped here and handled by Tier 3; [backend/adapters/workday.py](backend/adapters/workday.py) remains as a compatibility shim for `scrape_workday_instance()`).
3. **Universal Workday Registry (`backend/scrapers/workday/`)**: Dynamically loads verified `ACTIVE` Workday portals from MongoDB `workday_companies` and runs `run_workday_scrapers()` concurrently (`ThreadPoolExecutor(max_workers=2)`).

### 2.3 Central Processing Pipeline
- **[backend/normalizer.py](backend/normalizer.py)**: Standardizes raw scraper dicts into a uniform shape, parses experience strings (`min_exp`, `max_exp`), infers `country` from India or canonical country aliases, and passes through optional Workday metadata (`work_site`, `employment_type`, `role_tier`, `experience_level`, `experience_source`, `experience_confidence`, `ats_tenant`, `ats_career_site`, `source_job_url`, `prevalidated_track`, `last_seen_run_id`).
- **[backend/filters.py](backend/filters.py)**: Central qualification engine (`evaluate_job()`):
  - **Geography Gate**: Defaults to `INDIA` (`is_india_location()`) for legacy sources. Startup boards use `INDIA_OR_REMOTE` or `REMOTE_FROM_INDIA`. Workday passes explicit `geography_mode` (`INDIA`, `SELECTED`, `GLOBAL`, `GLOBAL_WITH_UNKNOWN`) and `include_unknown_locations`.
  - **Exclusion Gate**: Rejects management/non-engineering titles (`manager`, `director`, `recruiter`, `sales`, `finance`, etc.).
  - **Track Gate**: Matches normalized titles against `TECHNICAL_TRACKS` (or accepts Workday's `prevalidated_track` for specialized categories like Embedded/Security).
- **[backend/pipeline.py](backend/pipeline.py)**: `process_single_job()` runs normalization -> filtering -> domain enrichment ([backend/company_domains.py](backend/company_domains.py)) -> MongoDB upsert keyed on `{"company": ..., "job_id": ...}` with `$setOnInsert: {"first_seen_at": now_utc}`, `last_seen_at`, `status: "ACTIVE"`, and `missed_complete_runs: 0`.
- **[backend/notifier.py](backend/notifier.py)**: Supports Telegram formatting and delivery. The runner collects new inserts and queues the grouped digest through [outbox.py](backend/outbox.py) with expandable per-company blocks and quick-filter inline buttons.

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
| `jobs` | Unified job listings from custom, ATS, and Workday scrapers | Unique `(company, job_id)`; `(company, last_seen_run_id)`, `(status, last_seen_at DESC)` |
| `workday_companies` | Discovered & verified Workday portals with status lifecycle | Unique `(career_url)` |
| `scraper_runs` | Full-run summaries and Workday telemetry | `run_id`, `(source, company, started_at DESC)` |
| `notification_outbox` | Digest queue and retry state | Unique `event_id`, `(status, next_retry_at)`, `locked_until` |
| `source_health` | Latest per-source counts, consecutive failures and empty runs | Source name as `_id` |
| `scheduler_locks` | Distributed lease locks (`full_scraper`, `workday_scraper`) | Unique `(task)` |

`ensure_indexes()` deduplicates any pre-existing conflicts before creating unique indexes.

---

## 5. Frontend & Testing

- **Frontend (`frontend/`)**: React 19 + Vite single-page application (`frontend/src/App.jsx` and `frontend/src/components/`) that requests 12 jobs per page with server-side search, company selection and optional startup, remote and early-career filters. Jobs acquire `career_stage` when next processed. Telegram links use `?company=...`.
- **Automated Tests (`backend/tests/`)**: `pytest` suite using mocked HTTP and stubbed MongoDB (`tests/test_filters.py`, `tests/test_normalizer.py`, `tests/test_notifier.py`, `tests/test_pipeline.py`, `tests/test_scrapers_filtering.py`, and `tests/workday/`).

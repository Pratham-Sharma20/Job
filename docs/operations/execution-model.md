# Execution Model & Scheduling Ownership

## Primary Production Scheduler
- **Primary scheduler:** GitHub Actions (`.github/workflows/scrape.yml`), running daily at `07:00 UTC` (12:30 PM IST).
- **Flask API (`backend/app.py`):** Responsible for read APIs (`GET /jobs`, `GET /runs/<run_id>`), health probes (`GET /health`, `GET /ready`), and authorized manual triggers (`POST /scrape`).
- **In-process scheduler (`backend/scheduler.py`):** Disabled by default (`SCHEDULER_ENABLED=false`) so production does not duplicate GitHub Actions runs. Set `SCHEDULER_ENABLED=true` only in dedicated worker deployments or local development.

## Locking & Overlap Prevention
- All scheduled and manual runs acquire MongoDB lease locks in `scheduler_locks` via `backend/coordinator.py` and `backend/scrapers/workday/locks.py`.
- Full runs acquire both `full_scraper` and `workday_scraper`; Workday-only refreshes acquire `workday_scraper`.
- Lock acquisition uses an atomic `find_one_and_update(..., upsert=True)` and **fails closed** if MongoDB is unavailable.
- Manual `POST /scrape` requests return `409 Conflict` when an equivalent run is already active, and `202 Accepted` with a `run_id` when accepted.
- Leases expire automatically after 2 hours (`DEFAULT_LEASE_SECONDS = 7200`) so a crashed worker cannot permanently deadlock future runs.

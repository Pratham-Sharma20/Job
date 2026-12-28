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


## Deployment checks

Deploy the backend before the dashboard. The original GET /jobs array remains available. The dashboard requests paginated results with facets=1, repeated company parameters, q, early=1, startup=1 and remote_india=1. Older records receive career-stage labels on their next successful scrape.

GitHub Actions needs MONGO_URI, TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID as repository secrets. Set the optional FRONTEND_URL repository variable to the public dashboard URL for company buttons. The workflow runs offline tests before loading secrets, then starts the shared locked runner. Workflow concurrency queues runs without cancelling a running scrape.

Check GET /admin/sources with the configured ADMIN_API_TOKEN. FAILED indicates an explicit source or persistence error. ZERO_AFTER_RESULTS means the source once returned data but now returned none. EMPTY means no nonempty run has been recorded. Three consecutive empty runs also trigger a warning. A zero count is a signal to investigate, not proof of a broken site.

A scheduled digest gets a bounded follow-up delivery attempt. Unresolved delivery fails the workflow. Inspect notification_outbox by run_id. Due retries run on subsequent scrapes or every five minutes with the optional scheduler. For DEAD events use POST /admin/notifications/<event_id>/retry with the admin token. Confirmed chunks are skipped during retries. A crash between Telegram accepting a message and the database confirmation can still cause a duplicate.

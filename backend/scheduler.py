"""
Scheduler for automated periodic job scraping and outbox retries.
Uses shared MongoDB lease locks via coordinator.py.
"""

import logging
import time
import schedule

from coordinator import (
    acquire_run_locks,
    create_run_record,
    finalize_run_record,
    prepare_run_environment,
    release_run_locks,
)
from db import workday_companies_collection
from outbox import enqueue_digest_event, process_outbox_batch
from scrapers.workday.discovery.validator import validate_company
from scrapers.workday.index import run_workday_scrapers
from scrapers.workday.registry import load_active_workday_companies
from test import run_all_scrapers

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


def run_scrapers(trigger: str = "LOCAL_SCHEDULER"):
    """Runs all scrapers with shared execution locks, run lifecycle, and error isolation."""
    lock_ctx = acquire_run_locks("FULL")
    if not lock_ctx:
        logging.warning("Skipping scheduled full scrape: active lock held or unavailable.")
        return None

    run_id = lock_ctx["run_id"]
    locks = lock_ctx["locks"]
    metrics = []
    logging.info("Starting scheduled scrape run (run_id=%s)...", run_id)
    create_run_record(run_id, run_type="FULL", trigger=trigger)
    try:
        metrics = run_all_scrapers(run_id=run_id, trigger=trigger, manage_run_record=False)
        if trigger == "GITHUB_ACTIONS":
            from outbox import verify_run_delivery
            verify_run_delivery(run_id)
        finalize_run_record(run_id, metrics)
        successful = sum(1 for m in metrics if m.status == "SUCCESS")
        new_jobs = sum(m.new_jobs for m in metrics)
        logging.info(f"Scheduled run completed: {successful}/{len(metrics)} scrapers successful, {new_jobs} new jobs.")
        return metrics
    except Exception as e:
        finalize_run_record(run_id, metrics, status_override="FAILED", error_summary=str(e))
        logging.error(f"Fatal error during scheduled run: {e}", exc_info=True)
        return None
    finally:
        release_run_locks(run_id, locks)


def run_workday_only(trigger: str = "LOCAL_SCHEDULER"):
    """Runs the 12-hour Workday refresh with shared Workday lock and durable outbox alerts."""
    lock_ctx = acquire_run_locks("WORKDAY_ONLY")
    if not lock_ctx:
        logging.warning("Skipping scheduled Workday refresh: workday_scraper lock is held or unavailable.")
        return None

    run_id = lock_ctx["run_id"]
    locks = lock_ctx["locks"]
    logging.info("Starting scheduled Workday refresh (run_id=%s)...", run_id)
    create_run_record(run_id, run_type="WORKDAY_ONLY", trigger=trigger)
    try:
        prepare_run_environment()
        companies = load_active_workday_companies()
        metrics = run_workday_scrapers(companies)
        all_new_jobs = [job for m in metrics for job in m.new_job_docs]
        enqueue_digest_event(run_id, all_new_jobs)
        process_outbox_batch(max_events=10, worker_id=run_id)
        finalize_run_record(run_id, metrics)
        logging.info(f"Workday refresh completed: {len(metrics)} companies, {len(all_new_jobs)} new jobs.")
        return metrics
    except Exception as e:
        finalize_run_record(run_id, status_override="FAILED", error_summary=str(e))
        logging.error(f"Error during Workday refresh: {e}", exc_info=True)
        return None
    finally:
        release_run_locks(run_id, locks)


def verify_pending_workday_companies():
    """Validates PENDING Workday company candidates daily."""
    try:
        pending = list(workday_companies_collection.find({"status": "PENDING"}, {"_id": 0}))
        for company in pending:
            validate_company(company)
        logging.info(f"Verified {len(pending)} pending Workday companies.")
    except Exception as e:
        logging.error(f"Error verifying pending Workday companies: {e}", exc_info=True)


def flush_notification_outbox():
    """Processes any pending or retryable Telegram notification outbox events."""
    try:
        stats = process_outbox_batch(max_events=20)
        if stats["processed"] > 0:
            logging.info("Outbox flush stats: %s", stats)
    except Exception as e:
        logging.error(f"Error flushing notification outbox: {e}", exc_info=True)


# Schedule times (UTC when SCHEDULER_TIMEZONE=UTC)
schedule.every().day.at("06:30").do(verify_pending_workday_companies)
schedule.every().day.at("07:00").do(run_scrapers)
schedule.every().day.at("19:00").do(run_workday_only)
schedule.every(5).minutes.do(flush_notification_outbox)


def run_scheduler():
    logging.info("Scheduler started. Waiting for scheduled jobs...")
    while True:
        schedule.run_pending()
        time.sleep(60)


def start_scheduler_thread():
    import threading
    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()


if __name__ == "__main__":
    run_scheduler()

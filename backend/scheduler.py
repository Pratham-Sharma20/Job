"""
Scheduler for automated periodic job scraping.
Executes master scraping runner with per-scraper failure isolation and health metric logging.
"""

import schedule
import time
import logging
from test import run_all_scrapers
from db import ensure_indexes, workday_companies_collection
from notifier import send_grouped_telegram_digest
from scrapers.workday.discovery.validator import validate_company
from scrapers.workday.index import run_workday_scrapers
from scrapers.workday.locks import acquire_execution_lock, release_execution_lock
from scrapers.workday.registry import load_active_workday_companies

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")


def run_scrapers():
    """Runs all scrapers with shared Workday execution lock and error isolation."""
    full_lock = acquire_execution_lock("full_scraper")
    if not full_lock:
        logging.warning("Skipping scheduled full scrape: previous full_scraper run is still active or lock unavailable.")
        return

    wd_lock = acquire_execution_lock("workday_scraper")
    if not wd_lock:
        release_execution_lock("full_scraper", full_lock)
        logging.warning("Skipping scheduled full scrape: workday_scraper lock is held by an active run.")
        return

    logging.info("Starting scheduled scrape run (full_lock=%s, wd_lock=%s)...", full_lock, wd_lock)
    try:
        ensure_indexes()
        metrics = run_all_scrapers()
        successful = sum(1 for m in metrics if m.status == "SUCCESS")
        total = len(metrics)
        new_jobs = sum(m.new_jobs for m in metrics)
        logging.info(f"Scheduled run completed: {successful}/{total} scrapers successful, {new_jobs} new jobs discovered.")
    except Exception as e:
        logging.error(f"Fatal error during scheduled run: {e}", exc_info=True)
    finally:
        release_execution_lock("workday_scraper", wd_lock)
        release_execution_lock("full_scraper", full_lock)


def run_workday_only():
    """Runs the 12-hour Workday refresh with shared Workday lock and sends grouped Telegram alerts."""
    wd_lock = acquire_execution_lock("workday_scraper")
    if not wd_lock:
        logging.warning("Skipping scheduled Workday refresh: workday_scraper lock is held or unavailable.")
        return

    logging.info("Starting scheduled Workday refresh (wd_lock=%s)...", wd_lock)
    try:
        ensure_indexes()
        companies = load_active_workday_companies()
        metrics = run_workday_scrapers(companies)
        all_new_jobs = [job for m in metrics for job in m.new_job_docs]
        if all_new_jobs:
            send_grouped_telegram_digest(all_new_jobs)
        logging.info(f"Workday refresh completed: {len(metrics)} companies, {len(all_new_jobs)} new jobs.")
    except Exception as e:
        logging.error(f"Error during Workday refresh: {e}", exc_info=True)
    finally:
        release_execution_lock("workday_scraper", wd_lock)


def verify_pending_workday_companies():
    """Validates PENDING Workday company candidates daily."""
    try:
        pending = list(workday_companies_collection.find({"status": "PENDING"}, {"_id": 0}))
        for company in pending:
            validate_company(company)
        logging.info(f"Verified {len(pending)} pending Workday companies.")
    except Exception as e:
        logging.error(f"Error verifying pending Workday companies: {e}", exc_info=True)


# Schedule daily full scrape at 07:00 AM, evening Workday refresh at 19:00, and daily verification at 06:30
schedule.every().day.at("06:30").do(verify_pending_workday_companies)
schedule.every().day.at("07:00").do(run_scrapers)
schedule.every().day.at("19:00").do(run_workday_only)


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
    # If run directly as a script
    run_scheduler()

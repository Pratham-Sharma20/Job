"""
Execution Coordinator for Scraper Runs.
Manages run_id generation, run lifecycle records in `scraper_runs`,
and shared MongoDB lease locks across scheduled and manual triggers.
"""

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from db import ensure_indexes, scraper_runs_collection
from scrapers.workday.locks import (
    acquire_execution_lock,
    release_execution_lock,
    renew_execution_lock,
)

logger = logging.getLogger(__name__)


def create_run_record(
    run_id: str,
    run_type: str,
    trigger: str,
    tz_name: Optional[str] = None,
) -> Dict[str, Any]:
    """Creates an initial RUNNING record in `scraper_runs`."""
    now_utc = datetime.now(timezone.utc)
    doc: Dict[str, Any] = {
        "record_type": "RUN",
        "run_id": run_id,
        "run_type": run_type,
        "trigger": trigger,
        "status": "RUNNING",
        "started_at": now_utc,
        "finished_at": None,
        "heartbeat_at": now_utc,
        "timezone": tz_name or os.environ.get("SCHEDULER_TIMEZONE", "UTC"),
        "summary": {
            "sources_total": 0,
            "sources_succeeded": 0,
            "sources_partial": 0,
            "sources_failed": 0,
            "fetched": 0,
            "qualified": 0,
            "inserted": 0,
            "updated": 0,
            "rejected": 0,
        },
        "error_summary": None,
    }
    try:
        scraper_runs_collection.insert_one(doc)
    except Exception as exc:
        logger.warning("Could not persist initial run record %s: %s", run_id, exc)
    return doc


def finalize_run_record(
    run_id: str,
    metrics_list: Optional[List[Any]] = None,
    status_override: Optional[str] = None,
    error_summary: Optional[str] = None,
) -> str:
    """Computes terminal status (SUCCEEDED | PARTIAL | FAILED) and updates `scraper_runs`."""
    metrics = metrics_list or []
    sources_total = len(metrics)
    sources_succeeded = sum(1 for m in metrics if getattr(m, "status", "") == "SUCCESS")
    sources_failed = sum(1 for m in metrics if getattr(m, "status", "") != "SUCCESS")

    fetched = sum(getattr(m, "fetched", 0) for m in metrics)
    qualified = sum(getattr(m, "qualified", 0) for m in metrics)
    inserted = sum(getattr(m, "new_jobs", 0) for m in metrics)
    saved = sum(getattr(m, "saved", 0) for m in metrics)
    updated = max(0, saved - inserted)
    rejected = sum(sum(getattr(m, "rejection_reasons", {}).values()) for m in metrics)

    if status_override:
        terminal_status = status_override
    elif sources_total == 0:
        terminal_status = "FAILED" if error_summary else "SUCCEEDED"
    elif sources_failed == 0:
        terminal_status = "SUCCEEDED"
    elif sources_succeeded > 0:
        terminal_status = "PARTIAL"
    else:
        terminal_status = "FAILED"

    now_utc = datetime.now(timezone.utc)
    update_doc = {
        "status": terminal_status,
        "finished_at": now_utc,
        "heartbeat_at": now_utc,
        "summary": {
            "sources_total": sources_total,
            "sources_succeeded": sources_succeeded,
            "sources_partial": 0,
            "sources_failed": sources_failed,
            "fetched": fetched,
            "qualified": qualified,
            "inserted": inserted,
            "updated": updated,
            "rejected": rejected,
        },
        "error_summary": error_summary,
    }
    try:
        scraper_runs_collection.update_one(
            {"run_id": run_id, "record_type": "RUN"},
            {"$set": update_doc},
        )
    except Exception as exc:
        logger.warning("Could not finalize run record %s: %s", run_id, exc)

    return terminal_status


def acquire_run_locks(run_type: str = "FULL") -> Optional[Dict[str, str]]:
    """
    Acquires required locks for the requested run_type (`FULL` or `WORKDAY_ONLY`).
    Returns dict with `run_id` and `locks` if acquired, or None if conflict/unavailable.
    """
    run_id = f"{run_type.lower()}-{uuid.uuid4().hex[:12]}"
    if run_type == "WORKDAY_ONLY":
        wd_lock = acquire_execution_lock("workday_scraper", run_id=run_id)
        if not wd_lock:
            return None
        return {"run_id": run_id, "locks": ["workday_scraper"]}

    full_lock = acquire_execution_lock("full_scraper", run_id=run_id)
    if not full_lock:
        return None
    wd_lock = acquire_execution_lock("workday_scraper", run_id=run_id)
    if not wd_lock:
        release_execution_lock("full_scraper", run_id)
        return None
    return {"run_id": run_id, "locks": ["full_scraper", "workday_scraper"]}


def release_run_locks(run_id: str, locks: List[str]) -> None:
    for task in reversed(locks):
        release_execution_lock(task, run_id)


def renew_run_locks(run_id: str, locks: List[str]) -> bool:
    return all(renew_execution_lock(task, run_id) for task in locks)


def get_run_status(run_id: str) -> Optional[Dict[str, Any]]:
    """Fetches a run record and any associated per-source records."""
    run_doc = scraper_runs_collection.find_one(
        {"run_id": run_id, "record_type": "RUN"},
        {"_id": 0},
    )
    if not run_doc:
        return None
    return run_doc


def prepare_run_environment() -> None:
    """Ensures MongoDB indexes are initialized before a run starts."""
    ensure_indexes()

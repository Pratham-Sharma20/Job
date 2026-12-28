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

from db import ensure_indexes, scraper_runs_collection, source_health_collection
from pymongo import UpdateOne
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


def source_health(metric, previous, run_id, now):
    failed = metric.status != "SUCCESS" or bool(metric.rejection_reasons.get("db_error"))
    empty = not failed and metric.fetched == 0
    failures = previous.get("consecutive_failures", 0) + 1 if failed else 0
    zeros = previous.get("consecutive_empty", 0) + 1 if empty else 0
    last_nonempty = previous.get("last_nonempty_at")
    return {
        "run_id": run_id, "checked_at": now, "fetched": metric.fetched,
        "qualified": metric.qualified, "saved": metric.saved,
        "consecutive_failures": failures, "consecutive_empty": zeros,
        "last_success_at": previous.get("last_success_at") if failed else now,
        "last_nonempty_at": now if not failed and not empty else last_nonempty,
        "state": ("FAILED" if failed else "ZERO_AFTER_RESULTS" if empty and last_nonempty
                  else "EMPTY" if empty else "OK"),
    }


def update_source_health(metrics, run_id, now):
    sources = {m.scraper_name: m for m in metrics if isinstance(m.scraper_name, str)}
    if not sources:
        return []
    previous = {d["_id"]: d for d in source_health_collection.find({"_id": {"$in": list(sources)}})}
    writes, warnings = [], []
    for name, metric in sources.items():
        old = previous.get(name, {})
        if old.get("run_id") == run_id:
            continue
        health = source_health(metric, old, run_id, now)
        writes.append(UpdateOne({"_id": name}, {"$set": health}, upsert=True))
        if health["state"] in {"FAILED", "ZERO_AFTER_RESULTS"} or health["consecutive_empty"] >= 3:
            warnings.append(name)
            logger.warning("Source %s: %s (failures=%s, empty runs=%s)", name, health["state"],
                           health["consecutive_failures"], health["consecutive_empty"])
    if writes:
        source_health_collection.bulk_write(writes, ordered=False)
    return warnings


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
    try:
        warnings = update_source_health(metrics, run_id, now_utc)
    except Exception:
        logger.exception("Source monitoring failed for %s", run_id)
        warnings = None
    update_doc = {
        "source_warnings": warnings,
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
    # The lock relies on a unique task key even on the first CLI run.
    from db import scheduler_locks_collection
    scheduler_locks_collection.create_index([("task", 1)], unique=True)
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

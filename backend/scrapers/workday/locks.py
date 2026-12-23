"""
Database-backed lease lock to prevent overlapping scheduled/manual scraper executions.
Uses atomic MongoDB operations and fails closed if MongoDB is unavailable.
"""

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from pymongo import ReturnDocument
from pymongo.errors import DuplicateKeyError

from db import scheduler_locks_collection

logger = logging.getLogger(__name__)

DEFAULT_LEASE_SECONDS = 7200  # 2 hours


def acquire_execution_lock(
    task: str,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
    run_id: Optional[str] = None,
) -> Optional[str]:
    """
    Atomically attempts to acquire a lease lock for `task`.
    Returns the lock's run_id (owner_id) if acquired, or None if another active run holds
    the lease or if lock acquisition fails (fail-closed).
    """
    now_utc = datetime.now(timezone.utc)
    expires_at = now_utc + timedelta(seconds=lease_seconds)
    lock_run_id = run_id or f"{task}-{uuid.uuid4().hex[:12]}"

    try:
        # Single atomic find_one_and_update with upsert=True:
        # Succeeds if no lock doc exists yet, OR existing lock is not RUNNING, OR lease expired.
        # If an active RUNNING lock exists, filter matches nothing and upsert hits DuplicateKeyError.
        doc = scheduler_locks_collection.find_one_and_update(
            {
                "task": task,
                "$or": [
                    {"status": {"$ne": "RUNNING"}},
                    {"lease_expires_at": {"$lte": now_utc}},
                ],
            },
            {
                "$set": {
                    "task": task,
                    "status": "RUNNING",
                    "run_id": lock_run_id,
                    "owner_id": lock_run_id,
                    "started_at": now_utc,
                    "acquired_at": now_utc,
                    "heartbeat_at": now_utc,
                    "lease_expires_at": expires_at,
                    "expires_at": expires_at,
                }
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        if doc and doc.get("run_id") == lock_run_id:
            return lock_run_id
        return None
    except DuplicateKeyError:
        logger.info("Lock %s is already held by an active run.", task)
        return None
    except Exception as exc:
        logger.error("Execution lock check failed for %s (%s); failing closed.", task, exc)
        return None


def renew_execution_lock(
    task: str,
    run_id: str,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
) -> bool:
    """Extends the lease and heartbeat for an active lock owned by `run_id`."""
    now_utc = datetime.now(timezone.utc)
    expires_at = now_utc + timedelta(seconds=lease_seconds)
    try:
        res = scheduler_locks_collection.update_one(
            {"task": task, "run_id": run_id, "status": "RUNNING"},
            {
                "$set": {
                    "heartbeat_at": now_utc,
                    "lease_expires_at": expires_at,
                    "expires_at": expires_at,
                }
            },
        )
        return res.modified_count > 0
    except Exception as exc:
        logger.warning("Failed to renew execution lock for %s: %s", task, exc)
        return False


def release_execution_lock(task: str, run_id: str, status: str = "IDLE") -> None:
    """Releases the execution lock only if still owned by `run_id`."""
    try:
        scheduler_locks_collection.update_one(
            {"task": task, "run_id": run_id},
            {"$set": {"status": status, "finished_at": datetime.now(timezone.utc)}},
        )
    except Exception as exc:
        logger.warning("Failed to release execution lock for %s: %s", task, exc)

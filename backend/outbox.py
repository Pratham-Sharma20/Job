"""
Durable MongoDB Outbox for Telegram Notification Delivery.
Decouples job persistence from Telegram availability, supports per-chunk
idempotency, exponential backoff with jitter, and dead-letter handling.
"""

import logging
import os
import random
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from pymongo import ReturnDocument

from db import notification_outbox_collection
from notifier import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    _post_telegram_message,
    build_domain_digest_messages,
)

logger = logging.getLogger(__name__)

DEFAULT_MAX_ATTEMPTS = 8
DEFAULT_CLAIM_LEASE_SECONDS = 120


def _compute_next_retry(attempts: int, base_seconds: int = 30, max_seconds: int = 3600) -> datetime:
    delay = min(max_seconds, base_seconds * (2 ** max(0, attempts - 1)))
    jitter = random.uniform(0, min(15.0, delay * 0.25))
    return datetime.now(timezone.utc) + timedelta(seconds=delay + jitter)


def enqueue_digest_event(run_id: str, jobs: List[Dict[str, Any]]) -> Optional[str]:
    """
    Persists a NEW_JOBS_DIGEST outbox event with pre-built chunk payloads.
    Returns event_id if enqueued, or None if there are no qualifying digest messages.
    """
    if not jobs:
        return None

    messages = build_domain_digest_messages(jobs)
    if not messages:
        return None

    now_utc = datetime.now(timezone.utc)
    event_id = f"digest-{run_id}"
    chunks = [
        {
            "chunk_index": idx,
            "text": msg["text"],
            "reply_markup": msg.get("reply_markup"),
            "delivered": False,
        }
        for idx, msg in enumerate(messages)
    ]

    doc = {
        "event_id": event_id,
        "event_type": "NEW_JOBS_DIGEST",
        "run_id": run_id,
        "status": "PENDING",
        "payload": {"chunks": chunks, "job_count": len(jobs)},
        "attempts": 0,
        "max_attempts": DEFAULT_MAX_ATTEMPTS,
        "next_retry_at": now_utc,
        "locked_by": None,
        "locked_until": None,
        "created_at": now_utc,
        "updated_at": now_utc,
        "delivered_at": None,
        "last_error": None,
    }
    notification_outbox_collection.update_one({"event_id": event_id}, {"$setOnInsert": doc}, upsert=True)
    return event_id


def claim_next_outbox_event(
    worker_id: Optional[str] = None,
    lease_seconds: int = DEFAULT_CLAIM_LEASE_SECONDS,
) -> Optional[Dict[str, Any]]:
    """Atomically claims one due PENDING/RETRY outbox event (or expired PROCESSING lease)."""
    now_utc = datetime.now(timezone.utc)
    lease_until = now_utc + timedelta(seconds=lease_seconds)
    owner = worker_id or f"worker-{uuid.uuid4().hex[:8]}"

    return notification_outbox_collection.find_one_and_update(
        {
            "$or": [
                {"status": {"$in": ["PENDING", "RETRY"]}, "next_retry_at": {"$lte": now_utc}},
                {"status": "PROCESSING", "locked_until": {"$lte": now_utc}},
            ]
        },
        {
            "$set": {
                "status": "PROCESSING",
                "locked_by": owner,
                "locked_until": lease_until,
                "updated_at": now_utc,
            }
        },
        sort=[("next_retry_at", 1)],
        return_document=ReturnDocument.AFTER,
    )


def process_outbox_event(event: Dict[str, Any]) -> str:
    """
    Delivers undelivered digest chunks to Telegram and updates chunk/event state.
    Returns resulting event status: DELIVERED | RETRY | DEAD.
    """
    event_id = event["event_id"]
    claim = {"event_id": event_id}
    if event.get("locked_by"):
        claim.update(locked_by=event["locked_by"], status="PROCESSING")
    now_utc = datetime.now(timezone.utc)
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN") or TELEGRAM_BOT_TOKEN
    chat_id = os.environ.get("TELEGRAM_CHAT_ID") or TELEGRAM_CHAT_ID

    chunks = (event.get("payload") or {}).get("chunks") or []
    attempts = int(event.get("attempts") or 0) + 1
    max_attempts = int(event.get("max_attempts") or DEFAULT_MAX_ATTEMPTS)

    if not bot_token or not chat_id:
        err = "TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID not configured"
        new_status = "DEAD" if attempts >= max_attempts else "RETRY"
        notification_outbox_collection.update_one(
            claim,
            {
                "$set": {
                    "status": new_status,
                    "attempts": attempts,
                    "next_retry_at": _compute_next_retry(attempts),
                    "locked_by": None,
                    "locked_until": None,
                    "updated_at": now_utc,
                    "last_error": err,
                }
            },
        )
        return new_status

    all_delivered = True
    last_error: Optional[str] = None
    for chunk in chunks:
        if chunk.get("delivered"):
            continue
        if event.get("locked_by"):
            renewed = notification_outbox_collection.update_one(
                claim, {"$set": {"locked_until": datetime.now(timezone.utc) +
                                  timedelta(seconds=DEFAULT_CLAIM_LEASE_SECONDS)}}
            )
            if not renewed.matched_count:
                return "RETRY"
        ok = _post_telegram_message(
            bot_token=bot_token,
            chat_id=chat_id,
            text=chunk["text"],
            reply_markup=chunk.get("reply_markup"),
        )
        if ok:
            chunk["delivered"] = True
            # Persist per-chunk confirmation immediately to minimize duplicates on crash
            notification_outbox_collection.update_one(
                claim,
                {"$set": {"payload.chunks": chunks, "updated_at": datetime.now(timezone.utc)}},
            )
        else:
            all_delivered = False
            last_error = f"Telegram delivery failed on chunk {chunk.get('chunk_index')}"
            break

    if all_delivered:
        notification_outbox_collection.update_one(
            claim,
            {
                "$set": {
                    "status": "DELIVERED",
                    "attempts": attempts,
                    "payload.chunks": chunks,
                    "delivered_at": datetime.now(timezone.utc),
                    "locked_by": None,
                    "locked_until": None,
                    "updated_at": datetime.now(timezone.utc),
                    "last_error": None,
                }
            },
        )
        return "DELIVERED"

    new_status = "DEAD" if attempts >= max_attempts else "RETRY"
    notification_outbox_collection.update_one(
        claim,
        {
            "$set": {
                "status": new_status,
                "attempts": attempts,
                "next_retry_at": _compute_next_retry(attempts),
                "locked_by": None,
                "locked_until": None,
                "updated_at": datetime.now(timezone.utc),
                "last_error": last_error,
            }
        },
    )
    return new_status


def process_outbox_batch(max_events: int = 10, worker_id: Optional[str] = None) -> Dict[str, int]:
    """Processes up to `max_events` due outbox events."""
    stats = {"processed": 0, "delivered": 0, "retried": 0, "dead": 0}
    for _ in range(max_events):
        event = claim_next_outbox_event(worker_id=worker_id)
        if not event:
            break
        stats["processed"] += 1
        result = process_outbox_event(event)
        if result == "DELIVERED":
            stats["delivered"] += 1
        elif result == "RETRY":
            stats["retried"] += 1
        elif result == "DEAD":
            stats["dead"] += 1
    return stats


def retry_dead_event(event_id: str) -> bool:
    """Resets a DEAD outbox event back to PENDING for operator retry."""
    now_utc = datetime.now(timezone.utc)
    res = notification_outbox_collection.update_one(
        {"event_id": event_id, "status": "DEAD"},
        {
            "$set": {
                "status": "PENDING",
                "attempts": 0,
                "next_retry_at": now_utc,
                "locked_by": None,
                "locked_until": None,
                "updated_at": now_utc,
            }
        },
    )
    return res.modified_count > 0


def verify_run_delivery(run_id):
    """Give a scheduled digest one bounded retry before reporting a delivery failure."""
    import time
    query = {"run_id": run_id, "status": {"$ne": "DELIVERED"}}
    pending = notification_outbox_collection.find_one(query)
    if not pending:
        return
    if pending["status"] == "RETRY":
        due = pending["next_retry_at"].replace(tzinfo=timezone.utc)
        time.sleep(max(0, min(60, (due - datetime.now(timezone.utc)).total_seconds() + 1)))
    process_outbox_batch(max_events=20)
    if notification_outbox_collection.find_one(query):
        raise RuntimeError("Telegram digest not delivered. Inspect notification_outbox for this run.")

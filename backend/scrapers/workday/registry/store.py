"""
Workday Company Registry Store.
Uses MongoDB `workday_companies` collection when populated, with `companies.json` as initial seed.
Only verified ACTIVE companies are returned for scraping.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from db import workday_companies_collection

logger = logging.getLogger(__name__)

_SEED_PATH = Path(__file__).resolve().parent / "companies.json"


def _load_seed_json() -> List[Dict[str, Any]]:
    if not _SEED_PATH.exists():
        return []
    with open(_SEED_PATH, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, list) else []


def seed_workday_companies_from_json() -> int:
    """
    Seeds companies.json entries into workday_companies_collection as PENDING
    if not already present. Never auto-activates unverified entries.
    """
    entries = _load_seed_json()
    inserted = 0
    now_utc = datetime.now(timezone.utc)
    for entry in entries:
        career_url = entry.get("career_url")
        if not career_url:
            continue
        doc = {
            **entry,
            "status": entry.get("status") if entry.get("verified_at") else "PENDING",
            "discovered_at": entry.get("discovered_at") or now_utc,
        }
        res = workday_companies_collection.update_one(
            {"career_url": career_url},
            {"$setOnInsert": doc},
            upsert=True,
        )
        if res.upserted_id is not None:
            inserted += 1
    return inserted


def save_workday_company(company: Dict[str, Any], require_active: bool = True) -> Optional[Any]:
    """
    Upserts a Workday company record into workday_companies_collection.
    When require_active=True, non-ACTIVE records are not promoted to active scraping.
    """
    if require_active and company.get("status") != "ACTIVE":
        return None
    return workday_companies_collection.update_one(
        {"career_url": company["career_url"]},
        {"$set": company},
        upsert=True,
    )


def load_active_workday_companies() -> List[Dict[str, Any]]:
    """
    Loads all verified ACTIVE Workday companies from MongoDB.
    Requires both status == "ACTIVE" and verified_at != None so unverified records
    cannot bypass validation.
    """
    try:
        if workday_companies_collection.count_documents({}) == 0:
            seed_workday_companies_from_json()
        return list(
            workday_companies_collection.find(
                {"status": "ACTIVE", "verified_at": {"$ne": None}},
                {"_id": 0},
            )
        )
    except Exception as exc:
        logger.warning("Failed to load active Workday companies from DB: %s", exc)
        return []


def get_workday_registry_metrics() -> Dict[str, int]:
    """
    Returns distinct discovery, verification, and active-status metrics
    for the Workday company registry.
    """
    try:
        total = workday_companies_collection.count_documents({})
        verified = workday_companies_collection.count_documents({"verified_at": {"$ne": None}})
        active = workday_companies_collection.count_documents({"status": "ACTIVE"})
        blocked = workday_companies_collection.count_documents({"status": "BLOCKED"})
        pending = workday_companies_collection.count_documents({"status": "PENDING"})
        invalid = workday_companies_collection.count_documents({"status": "INVALID"})
        return {
            "companies_discovered": total,
            "companies_verified": verified,
            "companies_active": active,
            "companies_blocked": blocked,
            "companies_pending": pending,
            "companies_invalid": invalid,
        }
    except Exception as exc:
        logger.warning("Could not compute registry metrics: %s", exc)
        return {
            "companies_discovered": 0,
            "companies_verified": 0,
            "companies_active": 0,
            "companies_blocked": 0,
            "companies_pending": 0,
            "companies_invalid": 0,
        }

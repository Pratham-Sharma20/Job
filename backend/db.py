import os
from pathlib import Path
from dotenv import load_dotenv
from pymongo import MongoClient

# Load variables from .env file (safe no-op if file doesn't exist)
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)
load_dotenv()

MONGO_URI = os.environ.get("MONGO_URI")

if not MONGO_URI:
    raise EnvironmentError(
        "MONGO_URI is not set. Add it to your .env file or set it as an environment variable."
    )

client = MongoClient(MONGO_URI)

db = client["job_scraper_db"]
source_health_collection = db["source_health"]

jobs_collection = db["jobs"]
workday_companies_collection = db["workday_companies"]
scraper_runs_collection = db["scraper_runs"]
scheduler_locks_collection = db["scheduler_locks"]
notification_outbox_collection = db["notification_outbox"]


def _deduplicate_collection(collection, key_fields) -> int:
    """Removes duplicate documents for `key_fields`, keeping the newest _id."""
    group_id = {field: f"${field}" for field in key_fields}
    pipeline = [
        {"$sort": {"_id": -1}},
        {"$group": {"_id": group_id, "ids": {"$push": "$_id"}, "count": {"$sum": 1}}},
        {"$match": {"count": {"$gt": 1}}},
    ]
    removed = 0
    for doc in collection.aggregate(pipeline):
        duplicate_ids = doc["ids"][1:]
        if duplicate_ids:
            res = collection.delete_many({"_id": {"$in": duplicate_ids}})
            removed += res.deleted_count
    return removed


def ensure_indexes() -> None:
    """Deduplicates existing records if needed and creates required MongoDB indexes."""
    # Only scan for historic duplicates when a unique index is missing.
    for collection, fields in ((jobs_collection, ["company", "job_id"]),
                               (workday_companies_collection, ["career_url"]),
                               (scheduler_locks_collection, ["task"])):
        keys = [(field, 1) for field in fields]
        if not any(i.get("unique") and i["key"] == keys for i in collection.index_information().values()):
            _deduplicate_collection(collection, fields)
    jobs_collection.create_index([("career_stage", 1), ("last_seen_at", -1), ("_id", -1)])
    jobs_collection.create_index([("last_seen_at", -1), ("_id", -1)])
    jobs_collection.create_index([("company", 1), ("last_seen_at", -1), ("_id", -1)])

    jobs_collection.create_index([("company", 1), ("job_id", 1)], unique=True)
    jobs_collection.create_index([("company", 1), ("last_seen_run_id", 1)])
    jobs_collection.create_index([("status", 1), ("last_seen_at", -1)])
    workday_companies_collection.create_index([("career_url", 1)], unique=True)
    scraper_runs_collection.create_index([("run_id", 1)])
    scraper_runs_collection.create_index([("source", 1), ("company", 1), ("started_at", -1)])
    scheduler_locks_collection.create_index([("task", 1)], unique=True)
    notification_outbox_collection.create_index([("event_id", 1)], unique=True)
    notification_outbox_collection.create_index([("run_id", 1)])
    notification_outbox_collection.create_index([("status", 1), ("next_retry_at", 1)])
    notification_outbox_collection.create_index([("locked_until", 1)])

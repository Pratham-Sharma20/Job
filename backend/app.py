"""
Flask API Server for Job Aggregator Dashboard & Authorized Manual Triggers.
"""

import math
import os
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

from flask import Flask, jsonify, request
from flask_cors import CORS
from pymongo import ASCENDING, DESCENDING
from pymongo.errors import PyMongoError

from coordinator import (
    acquire_run_locks,
    create_run_record,
    finalize_run_record,
    get_run_status,
    release_run_locks,
)
from db import client as mongo_client, ensure_indexes, jobs_collection, source_health_collection
from outbox import retry_dead_event
from scheduler import start_scheduler_thread
from test import run_all_scrapers

app = Flask(__name__)

_cors_origins = os.environ.get("CORS_ALLOWED_ORIGINS", "*").strip()
if _cors_origins == "*":
    CORS(app)
else:
    CORS(app, origins=[o.strip() for o in _cors_origins.split(",") if o.strip()])

# Guard in-process scheduler behind explicit flag (default disabled so GitHub Actions is primary)
if os.environ.get("SCHEDULER_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}:
    start_scheduler_thread()

try:
    ensure_indexes()
except Exception as exc:
    print(f"Warning: could not initialize MongoDB indexes on startup: {exc}")

_ALLOWED_SORT_FIELDS = {
    "last_seen_at",
    "scraped_at",
    "posted_date",
    "company",
    "title",
    "min_exp",
}
_MAX_PAGE_LIMIT = 100
_MAX_QUERY_LEN = 120


def _is_authorized() -> Tuple[bool, Optional[Tuple[Any, int]]]:
    """Checks Bearer token if ADMIN_API_TOKEN is configured."""
    expected = os.environ.get("ADMIN_API_TOKEN", "").strip()
    if not expected:
        return True, None
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return False, (jsonify({"success": False, "error": "Authentication required"}), 401)
    token = auth_header[len("Bearer "):].strip()
    if token != expected:
        return False, (jsonify({"success": False, "error": "Forbidden"}), 403)
    return True, None


@app.route("/", methods=["GET"])
def home():
    return jsonify({"message": "Job scraper backend is running"})


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"}), 200


@app.route("/ready", methods=["GET"])
def ready():
    try:
        mongo_client.admin.command("ping")
        return jsonify({"status": "ready", "database": "connected"}), 200
    except Exception:
        return jsonify({"status": "unavailable", "database": "disconnected"}), 503


@app.route("/scrape", methods=["POST", "GET"])
def trigger_scrape():
    """Trigger scrapers execution asynchronously using shared coordinator locks."""
    if os.environ.get("ALLOW_MANUAL_SCRAPE", "true").strip().lower() not in {"1", "true", "yes", "on"}:
        return jsonify({"success": False, "error": "Manual scraping is disabled"}), 403

    ok, err_resp = _is_authorized()
    if not ok:
        return err_resp

    lock_ctx = acquire_run_locks("FULL")
    if not lock_ctx:
        return jsonify({
            "success": False,
            "error": "A scrape run is already in progress or lock is unavailable",
        }), 409

    run_id = lock_ctx["run_id"]
    locks = lock_ctx["locks"]
    create_run_record(run_id, run_type="MANUAL", trigger="API")

    def _run_in_background():
        try:
            metrics = run_all_scrapers(run_id=run_id, trigger="API", manage_run_record=False)
            finalize_run_record(run_id, metrics)
        except Exception as exc:
            finalize_run_record(run_id, status_override="FAILED", error_summary=str(exc))
        finally:
            release_run_locks(run_id, locks)

    try:
        threading.Thread(target=_run_in_background, daemon=True).start()
    except RuntimeError:
        release_run_locks(run_id, locks)
        finalize_run_record(run_id, status_override="FAILED", error_summary="Worker could not start")
        return jsonify({"success": False, "error": "Worker could not start"}), 503
    return jsonify({
        "success": True,
        "status": "RUNNING",
        "run_id": run_id,
        "message": "Scrape run accepted",
    }), 202


@app.route("/runs/<run_id>", methods=["GET"])
def get_run(run_id: str):
    try:
        doc = get_run_status(run_id)
        if not doc:
            return jsonify({"success": False, "error": "Run not found"}), 404
        return jsonify({"success": True, "data": doc}), 200
    except PyMongoError:
        return jsonify({"success": False, "error": "Database error"}), 500


@app.route("/admin/notifications/<event_id>/retry", methods=["POST"])
def retry_notification(event_id: str):
    ok, err_resp = _is_authorized()
    if not ok:
        return err_resp
    try:
        retried = retry_dead_event(event_id)
        if not retried:
            return jsonify({"success": False, "error": "Dead-letter event not found"}), 404
        return jsonify({"success": True, "event_id": event_id, "status": "PENDING"}), 200
    except PyMongoError:
        return jsonify({"success": False, "error": "Database error"}), 500


def _parse_int_param(name: str, default: int, min_val: int, max_val: int) -> Tuple[Optional[int], Optional[str]]:
    raw = request.args.get(name)
    if raw is None or raw == "":
        return default, None
    try:
        val = int(raw)
    except ValueError:
        return None, f"Parameter '{name}' must be an integer"
    if val < min_val or val > max_val:
        return None, f"Parameter '{name}' must be between {min_val} and {max_val}"
    return val, None


@app.get("/admin/sources")
def source_health():
    ok, error = _is_authorized()
    if not ok:
        return error
    try:
        return jsonify({"sources": list(source_health_collection.find({}).sort("_id", 1))})
    except PyMongoError:
        return jsonify({"error": "Database error"}), 503


@app.route("/jobs", methods=["GET"])
def get_jobs():
    # Preserve legacy plain-array response when called without pagination/filter query params
    has_query_controls = any(
        k in request.args
        for k in (
            "page", "limit", "company", "country", "track", "startup", "remote_india", "early", "facets",
            "employment_type", "work_site", "status", "q", "sort_by", "sort_order",
        )
    )
    try:
        if not has_query_controls:
            jobs = list(jobs_collection.find({}, {"_id": 0}))
            return jsonify(jobs)

        page, err = _parse_int_param("page", 1, 1, 100000)
        if err:
            return jsonify({"success": False, "error": err}), 400
        limit, err = _parse_int_param("limit", 25, 1, _MAX_PAGE_LIMIT)
        if err:
            return jsonify({"success": False, "error": err}), 400

        sort_by = request.args.get("sort_by", "last_seen_at").strip()
        if sort_by not in _ALLOWED_SORT_FIELDS:
            return jsonify({"success": False, "error": f"Unsupported sort_by field: {sort_by}"}), 400

        sort_order_str = request.args.get("sort_order", "desc").strip().lower()
        if sort_order_str not in {"asc", "desc"}:
            return jsonify({"success": False, "error": "sort_order must be 'asc' or 'desc'"}), 400
        sort_dir = ASCENDING if sort_order_str == "asc" else DESCENDING

        query: Dict[str, Any] = {}
        applied_filters: Dict[str, Any] = {}
        for field in ("company", "country", "track", "employment_type", "work_site", "status"):
            val = request.args.get(field)
            if val and val.strip():
                clean_val = val.strip()
                query[field] = clean_val
                applied_filters[field] = clean_val

        companies = [v.strip() for v in request.args.getlist("company") if v.strip()]
        if len(companies) > 1:
            query["company"] = {"$in": companies}
            applied_filters["company"] = companies
        if request.args.get("startup") == "1":
            query["company_tags"] = "startup"
        if request.args.get("remote_india") == "1":
            query.update(work_site="Remote", india_eligibility="ELIGIBLE")
        if request.args.get("early") == "1":
            query["career_stage"] = {"$in": ["Internship", "Entry level"]}

        q_text = request.args.get("q")
        if q_text and q_text.strip():
            clean_q = q_text.strip()
            if len(clean_q) > _MAX_QUERY_LEN:
                return jsonify({"success": False, "error": f"Query 'q' exceeds {_MAX_QUERY_LEN} characters"}), 400
            escaped = re.escape(clean_q)
            query["$or"] = [
                {"title": {"$regex": escaped, "$options": "i"}},
                {"company": {"$regex": escaped, "$options": "i"}},
                {"location": {"$regex": escaped, "$options": "i"}},
                {"source": {"$regex": escaped, "$options": "i"}},
            ]
            applied_filters["q"] = clean_q

        total = jobs_collection.count_documents(query)
        total_pages = math.ceil(total / limit) if total > 0 else 0
        skip = (page - 1) * limit

        cursor = (
            jobs_collection.find(query, {"_id": 0})
            .sort([(sort_by, sort_dir), ("_id", DESCENDING)])
            .skip(skip)
            .limit(limit)
        )
        data: List[Dict[str, Any]] = list(cursor)

        return jsonify({
            "success": True,
            "data": data,
            "companies": (sorted(c for c in jobs_collection.distinct("company") if c)
                          if request.args.get("facets") == "1" else []),
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "total_pages": total_pages,
                "has_next": page < total_pages,
                "has_previous": page > 1,
            },
            "filters": applied_filters,
        }), 200

    except PyMongoError:
        return jsonify({"success": False, "error": "Database error"}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(
        host="0.0.0.0",
        port=port,
        debug=False,
        use_reloader=False,
    )

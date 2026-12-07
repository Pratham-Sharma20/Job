"""
Universal Workday Scraper.
Handles pagination with completeness tracking, local title matching,
per-job detail extraction with error isolation, tenant circuit breaking,
and conservative run-ID-based job expiration.
"""

import logging
import time
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from db import jobs_collection, scraper_runs_collection, workday_companies_collection
from pipeline import PipelineMetrics, process_single_job

from .client import (
    WorkdayBlockedError,
    WorkdayClient,
    WorkdayClientError,
    WorkdayInvalidError,
    WorkdayTransientError,
)
from .config import (
    DETAIL_FETCH_ENABLED,
    EXPIRATION_GRACE_RUNS,
    MAX_JOBS_PER_COMPANY,
    PAGE_SIZE,
    REQUEST_DELAY,
    SCRAPER_CONFIG,
)
from .processors.job_normalizer import normalize_workday_job
from .processors.title_matcher import classify_job_title

logger = logging.getLogger(__name__)


def _build_facets(company: Dict[str, Any], geography_mode: str = "GLOBAL_WITH_UNKNOWN") -> Dict[str, Any]:
    """
    Builds Workday CXS appliedFacets.
    India-only `country_facets` are only applied in INDIA mode so GLOBAL / GLOBAL_WITH_UNKNOWN
    runs are not silently restricted to India.
    """
    facets: Dict[str, Any] = {}
    mode = (geography_mode or "GLOBAL_WITH_UNKNOWN").strip().upper()
    if company.get("applied_facets") and mode in ("INDIA", "SELECTED"):
        facets.update(company["applied_facets"])
    elif company.get("country_facets") and mode == "INDIA":
        param_name = company.get("facet_param") or "locationCountry"
        facets[param_name] = company["country_facets"]
    return facets


def fetch_all_jobs(
    company: Dict[str, Any],
    client: Optional[WorkdayClient] = None,
    applied_facets: Optional[Dict[str, Any]] = None,
    search_text: str = "",
    geography_mode: str = "GLOBAL_WITH_UNKNOWN",
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """
    Fetches accessible job listings up to MAX_JOBS_PER_COMPANY and returns
    (deduplicated_postings, pagination_meta).
    """
    wd_client = client or WorkdayClient(company)
    facets = applied_facets if applied_facets is not None else _build_facets(company, geography_mode=geography_mode)

    seen_keys = set()
    postings: List[Dict[str, Any]] = []
    offset = 0
    total_reported = 0
    max_limit_reached = False
    had_error = False

    while offset < MAX_JOBS_PER_COMPANY:
        response = wd_client.search_jobs(
            offset=offset,
            limit=PAGE_SIZE,
            search_text=search_text,
            applied_facets=facets,
        )
        page_postings = response.get("jobPostings") or []
        if offset == 0:
            total_reported = int(response.get("total") or len(page_postings))

        if not page_postings:
            break

        for item in page_postings:
            ext_path = item.get("externalPath") or ""
            bullets = item.get("bulletFields") or []
            dedupe_key = ext_path or (bullets[0] if bullets else item.get("title", ""))
            if dedupe_key in seen_keys:
                continue
            seen_keys.add(dedupe_key)
            postings.append(item)

        offset += PAGE_SIZE
        if offset >= MAX_JOBS_PER_COMPANY and total_reported >= MAX_JOBS_PER_COMPANY:
            max_limit_reached = True
            break

        if offset >= total_reported:
            break

        if REQUEST_DELAY > 0:
            sleep_fn(REQUEST_DELAY)

    pagination_complete = (not max_limit_reached) and (not had_error)
    pagination_meta = {
        "reported_total": total_reported,
        "fetched_count": len(postings),
        "total_reported": total_reported,
        "jobs_fetched": len(postings),
        "max_limit_reached": max_limit_reached,
        "pagination_complete": pagination_complete,
        "facet_partition_complete": True,
        "complete_run": pagination_complete,
        "expiration_eligible": pagination_complete,
    }
    return postings, pagination_meta


def fetch_job_details(
    company: Dict[str, Any],
    external_path: str,
    client: Optional[WorkdayClient] = None,
) -> Dict[str, Any]:
    """Fetches jobPostingInfo from Workday's CXS detail endpoint."""
    wd_client = client or WorkdayClient(company)
    response = wd_client.get_job_details(external_path)
    return response.get("jobPostingInfo") or {}


def _mark_company_status(
    company: Dict[str, Any],
    status: str,
    error_message: Optional[str] = None,
    retry_after: Optional[str] = None,
) -> None:
    career_url = company.get("career_url")
    if not career_url:
        return
    now_utc = datetime.now(timezone.utc)
    update_doc: Dict[str, Any] = {
        "status": status,
        "last_error": error_message,
        "last_scraped_at": now_utc,
    }
    if status == "BLOCKED":
        update_doc["blocked_at"] = now_utc
        update_doc["retry_after"] = retry_after
    elif status == "ACTIVE":
        update_doc["last_successful_at"] = now_utc
        update_doc["last_error"] = None

    try:
        workday_companies_collection.update_one(
            {"career_url": career_url},
            {"$set": update_doc},
            upsert=False,
        )
    except Exception as exc:
        logger.debug("Could not update workday_companies status for %s: %s", career_url, exc)


def _record_scraper_run(run_doc: Dict[str, Any]) -> None:
    try:
        scraper_runs_collection.insert_one(run_doc)
    except Exception as exc:
        logger.debug("Could not persist scraper_runs record: %s", exc)


def expire_stale_jobs(
    company_name: str,
    run_id: str,
    pagination_meta: Dict[str, Any],
    grace_runs: int = EXPIRATION_GRACE_RUNS,
) -> int:
    """
    Conservatively expires jobs only when inventory reconciliation is verified complete
    (expiration_eligible=True). Incomplete or capped runs never increment miss counts
    or expire existing jobs.
    """
    is_eligible = pagination_meta.get("expiration_eligible")
    if is_eligible is None:
        is_eligible = bool(pagination_meta.get("complete_run")) and not bool(pagination_meta.get("max_limit_reached"))
    if not is_eligible:
        return 0

    now_utc = datetime.now(timezone.utc)
    expired_count = 0
    try:
        stale_cursor = jobs_collection.find(
            {
                "company": company_name,
                "source": "Workday",
                "status": {"$ne": "EXPIRED"},
                "last_seen_run_id": {"$exists": True, "$ne": run_id},
            },
            {"_id": 1, "missed_complete_runs": 1},
        )
        for doc in stale_cursor:
            misses = int(doc.get("missed_complete_runs") or 0) + 1
            if misses >= grace_runs:
                jobs_collection.update_one(
                    {"_id": doc["_id"]},
                    {
                        "$set": {
                            "status": "EXPIRED",
                            "expired_at": now_utc,
                            "missed_complete_runs": misses,
                        }
                    },
                )
                expired_count += 1
            else:
                jobs_collection.update_one(
                    {"_id": doc["_id"]},
                    {"$set": {"missed_complete_runs": misses}},
                )
    except Exception as exc:
        logger.warning("Expiration check failed for %s: %s", company_name, exc)
    return expired_count


def scrape_company(
    company: Dict[str, Any],
    metrics: Optional[PipelineMetrics] = None,
    target_countries: Optional[List[str]] = None,
    geography_mode: Optional[str] = None,
    include_unknown_locations: Optional[bool] = None,
    enabled_categories: Optional[Iterable[str]] = None,
    client: Optional[WorkdayClient] = None,
    detail_fetch_enabled: bool = DETAIL_FETCH_ENABLED,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> PipelineMetrics:
    """
    Scrapes a single Workday company portal and forwards qualified jobs to pipeline.py.
    """
    company_name = company.get("company") or company.get("tenant", "Unknown")
    if metrics is None:
        metrics = PipelineMetrics(f"{company_name} (Workday)", defer_notifications=True)

    started_at = datetime.now(timezone.utc)
    run_id = f"workday-{company.get('tenant', 'unknown')}-{started_at.strftime('%Y%m%d%H%M%S')}"
    wd_client = client or WorkdayClient(company)
    wd_cfg = SCRAPER_CONFIG["workday"]
    resolved_countries = (
        target_countries
        if target_countries is not None
        else list(wd_cfg["target_countries"])  # type: ignore[index]
    )
    resolved_geo_mode = (
        geography_mode
        if geography_mode is not None
        else str(wd_cfg.get("geography_mode", "GLOBAL_WITH_UNKNOWN"))
    )
    resolved_include_unknown = (
        include_unknown_locations
        if include_unknown_locations is not None
        else bool(wd_cfg.get("include_unknown_locations", True))
    )

    pagination_meta: Dict[str, Any] = {
        "reported_total": 0,
        "fetched_count": 0,
        "total_reported": 0,
        "jobs_fetched": 0,
        "max_limit_reached": False,
        "pagination_complete": False,
        "facet_partition_complete": False,
        "complete_run": False,
        "expiration_eligible": False,
    }
    matched_count = 0
    saved_before = metrics.saved
    new_before = metrics.new_jobs

    try:
        if not wd_client.check_access_policy():
            msg = f"robots.txt disallowed or unavailable for {company_name}"
            logger.warning(msg)
            metrics.finish(status="ERROR", error_message=msg)
            _record_scraper_run(
                {
                    "run_id": run_id,
                    "source": "WORKDAY",
                    "company": company_name,
                    "started_at": started_at,
                    "completed_at": datetime.now(timezone.utc),
                    "pagination": pagination_meta,
                    "jobs_fetched": 0,
                    "jobs_matched": 0,
                    "jobs_inserted": 0,
                    "jobs_updated": 0,
                    "status": "ERROR",
                    "error_message": msg,
                }
            )
            return metrics

        # Support optional facet partitioning when a board exceeds 2000 jobs
        has_facet_partitions = bool(company.get("facet_partitions"))
        facet_partitions: List[Optional[Dict[str, Any]]] = company.get("facet_partitions") or [None]
        all_postings: List[Dict[str, Any]] = []
        seen_paths = set()
        any_incomplete = False
        any_max_reached = False
        total_reported_sum = 0

        search_queries = company.get("search_queries") or [""]
        is_full_unfiltered_scan = (
            not has_facet_partitions
            and search_queries == [""]
            and not _build_facets(company, geography_mode=resolved_geo_mode)
        )

        for partition_facets in facet_partitions:
            for query_text in search_queries:
                postings, meta = fetch_all_jobs(
                    company,
                    client=wd_client,
                    applied_facets=partition_facets,
                    search_text=query_text,
                    geography_mode=resolved_geo_mode,
                    sleep_fn=sleep_fn,
                )
                total_reported_sum = max(total_reported_sum, meta["total_reported"])
                if meta["max_limit_reached"]:
                    any_max_reached = True
                if not meta["complete_run"]:
                    any_incomplete = True

                for item in postings:
                    key = item.get("externalPath") or item.get("title")
                    if key not in seen_paths:
                        seen_paths.add(key)
                        all_postings.append(item)

        pagination_complete = (not any_incomplete) and (not any_max_reached)
        inventory_coverage_verified = is_full_unfiltered_scan or bool(company.get("facet_partition_exhaustive"))
        expiration_eligible = pagination_complete and inventory_coverage_verified and (not any_max_reached)
        pagination_meta = {
            "reported_total": total_reported_sum,
            "fetched_count": len(all_postings),
            "total_reported": total_reported_sum,
            "jobs_fetched": len(all_postings),
            "max_limit_reached": any_max_reached,
            "pagination_complete": pagination_complete,
            "inventory_coverage_verified": inventory_coverage_verified,
            "facet_partition_complete": inventory_coverage_verified,
            "complete_run": pagination_complete,
            "expiration_eligible": expiration_eligible,
        }

        for listing in all_postings:
            title = listing.get("title") or ""
            if not classify_job_title(title, enabled_categories=enabled_categories):
                metrics.record_fetch()
                metrics.record_rejection("non_technical")
                continue

            matched_count += 1
            details: Dict[str, Any] = {}
            external_path = listing.get("externalPath") or ""

            if detail_fetch_enabled and external_path:
                clean_ext = external_path if external_path.startswith("/") else f"/{external_path}"
                detail_cxs_path = f"/wday/cxs/{company['tenant']}/{company['site']}{clean_ext}"
                if not wd_client.check_access_policy(detail_cxs_path):
                    logger.warning("robots.txt disallowed detail endpoint %s for %s", detail_cxs_path, company_name)
                else:
                    try:
                        if REQUEST_DELAY > 0:
                            sleep_fn(REQUEST_DELAY)
                        details = fetch_job_details(company, external_path, client=wd_client)
                    except WorkdayBlockedError:
                        raise
                    except (WorkdayTransientError, WorkdayInvalidError, WorkdayClientError) as err:
                        logger.warning("Could not fetch job details for %s (%s): %s", company_name, external_path, err)
                        details = {}

            raw_job = normalize_workday_job(
                company_cfg=company,
                listing=listing,
                details=details,
                enabled_categories=enabled_categories,
                run_id=run_id,
            )
            if not raw_job:
                continue

            process_single_job(
                raw_job,
                metrics=metrics,
                target_countries=resolved_countries,
                geography_mode=resolved_geo_mode,
                include_unknown_locations=resolved_include_unknown,
            )

        expire_stale_jobs(company_name, run_id, pagination_meta)
        _mark_company_status(company, "ACTIVE")
        metrics.finish(status="SUCCESS")

    except WorkdayBlockedError as blocked_err:
        pagination_meta["complete_run"] = False
        pagination_meta["pagination_complete"] = False
        pagination_meta["expiration_eligible"] = False
        _mark_company_status(
            company,
            "BLOCKED",
            error_message=str(blocked_err),
            retry_after=blocked_err.retry_after,
        )
        metrics.finish(status="ERROR", error_message=str(blocked_err))
        logger.error("Workday tenant blocked for %s: %s", company_name, blocked_err)

    except Exception as exc:
        pagination_meta["complete_run"] = False
        pagination_meta["pagination_complete"] = False
        pagination_meta["expiration_eligible"] = False
        _mark_company_status(company, "ACTIVE", error_message=str(exc))
        metrics.finish(status="ERROR", error_message=str(exc))
        logger.error("Error scraping Workday for %s: %s", company_name, exc)

    total_saved = metrics.saved - saved_before
    inserted = metrics.new_jobs - new_before
    updated = max(0, total_saved - inserted)

    _record_scraper_run(
        {
            "run_id": run_id,
            "source": "WORKDAY",
            "company": company_name,
            "started_at": started_at,
            "completed_at": datetime.now(timezone.utc),
            "pagination": pagination_meta,
            "jobs_fetched": pagination_meta["jobs_fetched"],
            "jobs_matched": matched_count,
            "jobs_inserted": inserted,
            "jobs_updated": updated,
            "status": metrics.status,
            "error_message": metrics.error_message,
        }
    )
    return metrics

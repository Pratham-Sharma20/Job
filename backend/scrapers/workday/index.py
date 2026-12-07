"""
Concurrent Runner Entry Point for Universal Workday Scrapers.
"""

from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional

from pipeline import PipelineMetrics

from .config import MAX_WORKERS, SCRAPER_CONFIG
from .scraper import scrape_company


def run_workday_scrapers(
    companies: List[Dict[str, Any]],
    target_countries: Optional[List[str]] = None,
    geography_mode: Optional[str] = None,
    include_unknown_locations: Optional[bool] = None,
    max_workers: int = MAX_WORKERS,
) -> List[PipelineMetrics]:
    """
    Executes Workday scraping across active companies with bounded concurrency.
    """
    if not companies:
        return []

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

    results: List[PipelineMetrics] = []
    with ThreadPoolExecutor(max_workers=max(1, max_workers)) as executor:
        futures = [
            executor.submit(
                scrape_company,
                company,
                None,
                resolved_countries,
                resolved_geo_mode,
                resolved_include_unknown,
            )
            for company in companies
        ]
        for future in futures:
            results.append(future.result())

    return results

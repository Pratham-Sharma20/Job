"""
Greenhouse ATS Adapter.
Fetches jobs for Greenhouse-hosted career boards and forwards to the pipeline.
Supports optional India-location pre-filtering to avoid sending global roles
through the full pipeline when the board covers all regions.
"""

import requests
from typing import Optional
from pipeline import process_jobs_batch, PipelineMetrics

from filters import is_india_location


def scrape_greenhouse_board(
    company: str,
    board: str,
    metrics: Optional[PipelineMetrics] = None,
    india_only: bool = False,
):
    """Scrapes a specific Greenhouse board and forwards raw jobs to pipeline.

    Args:
        india_only: When True, only jobs with an India office location are
                    forwarded to the pipeline. Useful for global boards like
                    Rubrik and Postman that list worldwide openings.
    """
    if metrics is None:
        metrics = PipelineMetrics(f"{company} (Greenhouse)")

    from adapters.boards import fetch_board
    try:
        rows = list(fetch_board(company, {"provider": "greenhouse", "board": board}))
        if india_only:
            rows = [row for row in rows if is_india_location(row["location"])]
        process_jobs_batch(rows, metrics)
        metrics.finish()
    except Exception as exc:
        metrics.finish(status="ERROR", error_message=str(exc))
    return metrics

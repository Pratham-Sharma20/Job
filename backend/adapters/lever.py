"""
Lever ATS Adapter.
Fetches jobs for Lever-hosted career boards and forwards to the pipeline.
"""

import requests
from typing import Optional
from pipeline import process_jobs_batch, PipelineMetrics

def scrape_lever_board(company: str, board: str, metrics: Optional[PipelineMetrics] = None):
    """Scrapes a specific Lever board and forwards raw jobs to pipeline."""
    if metrics is None:
        metrics = PipelineMetrics(f"{company} (Lever)")

    from adapters.boards import fetch_board
    try:
        rows = list(fetch_board(company, {"provider": "lever", "board": board}))
        process_jobs_batch(rows, metrics)
        metrics.finish()
    except Exception as exc:
        metrics.finish(status="ERROR", error_message=str(exc))
    return metrics

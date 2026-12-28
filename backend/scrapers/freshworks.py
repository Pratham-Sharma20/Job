"""
Freshworks Careers Scraper.
Scrapes Freshworks SmartRecruiters API directly with pagination and error isolation.
"""

import os
import sys
import requests
from typing import Optional

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import PipelineMetrics
from companies import COMPANIES
from adapters.registry import run_configured


def scrape_freshworks(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Compatibility entry point for standalone runs."""
    metrics = metrics or PipelineMetrics("Freshworks")
    return run_configured("Freshworks", COMPANIES["Freshworks"], metrics)


if __name__ == "__main__":
    print(scrape_freshworks().summary_line())

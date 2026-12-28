"""
ServiceNow Careers Scraper.
Scrapes ServiceNow Careers (https://careers.servicenow.com) via official SmartRecruiters API.
"""

import os
import sys
import requests
from typing import Optional

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import PipelineMetrics
from companies import COMPANIES
from adapters.registry import run_configured


def scrape_servicenow(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Compatibility entry point for standalone runs."""
    metrics = metrics or PipelineMetrics("ServiceNow")
    return run_configured("ServiceNow", COMPANIES["ServiceNow"], metrics)


if __name__ == "__main__":
    print(scrape_servicenow().summary_line())

"""
Khatabook Careers Scraper.
Scrapes Khatabook openings with failure isolation.
"""

import os
import sys
import requests
from bs4 import BeautifulSoup
from typing import Optional

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

KHATABOOK_URL = "https://khatabook.com"


def scrape_khatabook(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Khatabook careers with error isolation."""
    if metrics is None:
        metrics = PipelineMetrics("Khatabook")

    raw_jobs = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        res = requests.get(KHATABOOK_URL, headers=headers, timeout=10)
        soup = BeautifulSoup(res.text, "html.parser")

        for a in soup.find_all("a", href=True):
            href = a["href"]
            if any(k in href.lower() for k in ["career", "job", "opening"]):
                raw_jobs.append({
                    "job_id": f"khatabook-{abs(hash(href))}",
                    "company": "Khatabook",
                    "title": a.text.strip() or "Engineering Role",
                    "location": "Bengaluru, India",
                    "country": "India",
                    "apply_link": href if href.startswith("http") else f"{KHATABOOK_URL}{href}",
                    "source": "Khatabook Careers",
                })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Khatabook: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_khatabook()
    print(m.summary_line())

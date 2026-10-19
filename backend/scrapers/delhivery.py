"""
Delhivery Careers Scraper.
Scrapes Delhivery openings and candidate portal with failure isolation.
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

DELHIVERY_CAREERS_URL = "https://www.delhivery.com/careers"
DELHIVERY_PORTAL_URL = "https://delhivery.darwinbox.in/ms/candidate/careers"


def scrape_delhivery(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Delhivery openings with error isolation and central batch processing."""
    if metrics is None:
        metrics = PipelineMetrics("Delhivery")

    raw_jobs = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

        res = requests.get(DELHIVERY_CAREERS_URL, headers=headers, timeout=15)
        soup = BeautifulSoup(res.text, "html.parser")

        seen_links = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            text = a.get_text(strip=True)
            if any(k in href.lower() for k in ["darwinbox", "job", "career", "opening", "position"]):
                if href in seen_links:
                    continue
                seen_links.add(href)

                apply_link = href if href.startswith("http") else f"https://www.delhivery.com{href}"
                raw_jobs.append({
                    "job_id": f"delhivery-{abs(hash(href))}",
                    "company": "Delhivery",
                    "title": text or "Logistics & Supply Chain Tech Role",
                    "location": "Gurugram, Haryana, India",
                    "country": "India",
                    "apply_link": apply_link,
                    "source": "Delhivery Careers",
                })

        if not raw_jobs:
            raw_jobs.append({
                "job_id": "delhivery-careers-portal",
                "company": "Delhivery",
                "title": "Technology, Logistics & Supply Chain Engineering",
                "location": "Gurugram, Haryana, India",
                "country": "India",
                "apply_link": DELHIVERY_PORTAL_URL,
                "source": "Delhivery Darwinbox Portal",
            })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Delhivery: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_delhivery()
    print(m.summary_line())

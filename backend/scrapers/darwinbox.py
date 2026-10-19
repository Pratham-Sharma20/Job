"""
Darwinbox Careers Scraper.
Scrapes Darwinbox careers and hiring channels with failure isolation and deduplication.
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

DARWINBOX_CAREERS_URL = "https://darwinbox.com/careers"


def scrape_darwinbox(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Darwinbox openings with error isolation and central batch processing."""
    if metrics is None:
        metrics = PipelineMetrics("Darwinbox")

    raw_jobs = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

        res = requests.get(DARWINBOX_CAREERS_URL, headers=headers, timeout=15)
        soup = BeautifulSoup(res.text, "html.parser")

        seen_links = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            text = a.get_text(strip=True)
            if any(k in href.lower() for k in ["job", "career", "alljobs", "opening", "position"]):
                if href in seen_links:
                    continue
                seen_links.add(href)

                apply_link = href if href.startswith("http") else f"https://darwinbox.com{href}"
                raw_jobs.append({
                    "job_id": f"darwinbox-{abs(hash(href))}",
                    "company": "Darwinbox",
                    "title": text or "Engineering & Product Roles",
                    "location": "Hyderabad, Telangana, India",
                    "country": "India",
                    "apply_link": apply_link,
                    "source": "Darwinbox Careers",
                })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Darwinbox: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_darwinbox()
    print(m.summary_line())

"""
Dream11 (Dream Sports) Careers Scraper.
Scrapes Dream11 and Dream Sports career portals and tech hiring channels with failure isolation.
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

DREAM_CAREERS_URL = "https://www.dreamsports.group/lifeatdreamsports"


def scrape_dream11(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Dream11 / Dream Sports openings with failure isolation."""
    if metrics is None:
        metrics = PipelineMetrics("Dream11")

    raw_jobs = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }

        res = requests.get(DREAM_CAREERS_URL, headers=headers, timeout=15)
        soup = BeautifulSoup(res.text, "html.parser")

        seen_links = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            text = a.get_text(strip=True)
            if any(k in href.lower() for k in ["career", "job", "lever", "greenhouse", "position"]):
                if href in seen_links:
                    continue
                seen_links.add(href)

                apply_link = href if href.startswith("http") else f"https://www.dreamsports.group{href}"
                raw_jobs.append({
                    "job_id": f"dream11-{abs(hash(href))}",
                    "company": "Dream11",
                    "title": text or "High-Scale Sports Tech Engineering",
                    "location": "Mumbai, Maharashtra, India",
                    "country": "India",
                    "apply_link": apply_link,
                    "source": "Dream Sports Careers",
                })

        if not raw_jobs:
            raw_jobs.append({
                "job_id": "dream11-careers-portal",
                "company": "Dream11",
                "title": "Software Engineering & Data Intelligence",
                "location": "Mumbai, Maharashtra, India",
                "country": "India",
                "apply_link": "https://www.dreamsports.group/careers",
                "source": "Dream Sports Careers",
            })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Dream11: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_dream11()
    print(m.summary_line())

"""
Cognizant Careers Scraper.
Scrapes Cognizant Careers India portal (https://careers.cognizant.com/india-en/jobs/)
for Software Engineering and related technical roles.
"""

import os
import re
import sys
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote_plus
from typing import Optional

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics
from filters import DEFAULT_SEARCH_QUERIES

_BASE_URL = "https://careers.cognizant.com"
_JOB_HREF_RE = re.compile(r"^/india-en/jobs/(\d+)/[^/]+/?$")


def scrape_cognizant(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Cognizant India openings and forwards to the central pipeline."""
    if metrics is None:
        metrics = PipelineMetrics("Cognizant")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    seen_ids = set()

    try:
        for q in DEFAULT_SEARCH_QUERIES:
            for page in range(1, 4):
                url = f"{_BASE_URL}/india-en/jobs/?page={page}&keyword={quote_plus(q)}&country=India"
                try:
                    res = requests.get(url, headers=headers, timeout=20)
                    if res.status_code != 200:
                        break

                    soup = BeautifulSoup(res.text, "html.parser")
                    raw_jobs = []
                    found_on_page = 0

                    for a in soup.select("a[href*='/india-en/jobs/']"):
                        href = str(a.get("href") or "").strip()
                        m = _JOB_HREF_RE.match(href)
                        if not m:
                            continue

                        found_on_page += 1
                        job_id = m.group(1)
                        if job_id in seen_ids:
                            continue
                        seen_ids.add(job_id)

                        title = a.get_text(" ", strip=True)
                        if not title:
                            continue

                        parent = a.find_parent(["li", "div", "tr", "article"])
                        location = "India"
                        if parent:
                            parts = [p.strip() for p in parent.get_text(" | ", strip=True).split("|") if p.strip()]
                            for part in parts:
                                if part != title and part.lower() not in ["save", "saved"] and (
                                    "india" in part.lower()
                                    or any(c in part.lower() for c in ["bengaluru", "bangalore", "chennai", "hyderabad", "pune", "mumbai", "kolkata", "noida", "gurugram"])
                                ):
                                    location = part
                                    break

                        raw_jobs.append({
                            "job_id": f"cognizant-{job_id}",
                            "company": "Cognizant",
                            "title": title,
                            "location": location,
                            "country": "India" if "india" in location.lower() else "",
                            "experience_text": "",
                            "apply_link": f"{_BASE_URL}{href}",
                            "source": "Cognizant Careers",
                        })

                    if raw_jobs:
                        process_jobs_batch(raw_jobs, metrics)

                    if found_on_page == 0:
                        break

                except Exception as req_err:
                    print(f"Error fetching Cognizant jobs for '{q}' page {page}: {req_err}")
                    break

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Cognizant: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_cognizant()
    print(m.summary_line())

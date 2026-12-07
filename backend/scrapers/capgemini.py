"""
Capgemini India Careers Scraper.
Queries Capgemini's official JobStream API (capgemini.com/in-en/careers)
for Software Engineering and related technical roles in India.
"""

import os
import sys
import requests
from urllib.parse import quote_plus
from typing import Optional

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics
from filters import DEFAULT_SEARCH_QUERIES

_JOBSTREAM_URL = "https://cg-jobstream-api.azurewebsites.net/api/job-search"


def scrape_capgemini(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Capgemini India openings from the official Capgemini JobStream API."""
    if metrics is None:
        metrics = PipelineMetrics("Capgemini")

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
    }

    seen_ids = set()
    page_size = 50
    max_pages = 4

    try:
        for query in DEFAULT_SEARCH_QUERIES:
            for page in range(1, max_pages + 1):
                url = (
                    f"{_JOBSTREAM_URL}?page={page}&size={page_size}"
                    f"&country_code=in-en&search={quote_plus(query)}"
                )
                try:
                    res = requests.get(url, headers=headers, timeout=20)
                    if res.status_code != 200:
                        break

                    jobs = res.json().get("data") or []
                    if not jobs:
                        break

                    raw_jobs = []
                    for job in jobs:
                        job_id = str(job.get("id") or job.get("ref") or "").strip()
                        title = str(job.get("title") or "").strip()
                        if not job_id or not title or job_id in seen_ids:
                            continue
                        seen_ids.add(job_id)

                        loc = str(job.get("location") or "").strip()
                        if not loc:
                            loc = "India"
                        elif "india" not in loc.lower():
                            loc = f"{loc}, India"

                        apply_link = str(
                            job.get("apply_job_url") or job.get("wp_url") or ""
                        ).strip()
                        if not apply_link:
                            apply_link = "https://www.capgemini.com/in-en/careers/join-capgemini/job-search/"

                        raw_jobs.append({
                            "job_id": f"capgemini-{job_id}",
                            "company": "Capgemini",
                            "title": title,
                            "location": loc,
                            "country": "India",
                            "experience_text": str(job.get("experience_level") or ""),
                            "apply_link": apply_link,
                            "posted_date": str(job.get("updated_at") or ""),
                            "description": str(job.get("description_stripped") or "")[:500],
                            "source": "Capgemini Careers",
                        })

                    if raw_jobs:
                        process_jobs_batch(raw_jobs, metrics)

                    if len(jobs) < page_size:
                        break

                except Exception as req_err:
                    print(f"Error fetching Capgemini jobs for '{query}' page {page}: {req_err}")
                    break

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Capgemini: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_capgemini()
    print(m.summary_line())

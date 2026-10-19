"""
Jupiter Money Careers Scraper.
Scrapes Jupiter's Keka ATS public API and processes jobs through the pipeline.
"""

import os
import sys
import requests
from typing import Optional

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

JUPITER_KEKA_URL = "https://jupiter.keka.com/careers/api/embedjobs/default/active/b5279857-cf81-4dde-a215-fc48957ee2b5"


def scrape_jupiter(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Jupiter Money careers via Keka ATS."""
    if metrics is None:
        metrics = PipelineMetrics("Jupiter")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json",
    }

    try:
        res = requests.get(JUPITER_KEKA_URL, headers=headers, timeout=15)
        res.raise_for_status()
        jobs_data = res.json()

        if not isinstance(jobs_data, list):
            metrics.finish(status="ERROR", error_message="Unexpected Keka API response format")
            return metrics

        raw_jobs = []
        for job in jobs_data:
            job_id = str(job.get("id", ""))
            title = job.get("title", "")
            exp_text = job.get("experience", "")

            # Locations
            loc_list = job.get("jobLocations") or []
            locations = [l.get("city") or l.get("name") for l in loc_list if l.get("city") or l.get("name")]
            location_str = ", ".join(locations) if locations else "Bengaluru, India"

            apply_link = f"https://jupiter.keka.com/careers/jobdetails/{job_id}"

            raw_jobs.append({
                "job_id": f"jupiter-{job_id}",
                "company": "Jupiter",
                "title": title,
                "location": location_str,
                "country": "India",
                "experience_text": exp_text,
                "apply_link": apply_link,
                "posted_date": str(job.get("publishedOn") or ""),
                "description": (job.get("excerpt") or "")[:400],
                "source": "Keka ATS",
            })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Jupiter: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_jupiter()
    print(m.summary_line())

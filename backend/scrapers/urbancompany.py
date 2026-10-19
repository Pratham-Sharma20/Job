"""
Urban Company Careers Scraper.
Scrapes Urban Company openings directly from their platform gateway API with failure isolation.
"""

import os
import sys
import requests
from typing import Optional

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

URBANCOMPANY_API_URL = "https://www.urbanclap.com/api/v2/platform-gateway/getAllJobs"


def scrape_urbancompany(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Urban Company jobs via platform gateway API."""
    if metrics is None:
        metrics = PipelineMetrics("UrbanCompany")

    raw_jobs = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Content-Type": "application/json",
            "Referer": "https://careers.urbancompany.com/",
        }

        res = requests.post(URBANCOMPANY_API_URL, json={}, headers=headers, timeout=15)
        res.raise_for_status()

        data = res.json()
        jobs = data.get("jobs", []) or data.get("data", {}).get("jobs", [])

        for j in jobs:
            job_id = j.get("job_id") or j.get("job_code")
            title = j.get("job_title", "")
            locations = j.get("location", [])
            location_str = ", ".join(locations) if isinstance(locations, list) else str(locations or "Gurugram, India")

            is_india = any(
                k in location_str.lower()
                for k in ["india", "gurugram", "gurgaon", "bangalore", "bengaluru", "chennai", "mumbai", "delhi"]
            )

            apply_url = j.get("apply_url") or f"https://careers.urbancompany.com/jobs/{job_id}"

            raw_jobs.append({
                "job_id": f"urbancompany-{job_id}",
                "company": "Urban Company",
                "title": title,
                "location": location_str,
                "country": "India" if is_india else location_str,
                "apply_link": apply_url,
                "source": "Urban Company Gateway API",
            })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Urban Company: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_urbancompany()
    print(m.summary_line())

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

from pipeline import process_jobs_batch, PipelineMetrics

SMARTRECRUITERS_URL = "https://api.smartrecruiters.com/v1/companies/freshworks/postings"


def scrape_freshworks(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Freshworks postings via SmartRecruiters API."""
    if metrics is None:
        metrics = PipelineMetrics("Freshworks")

    raw_jobs = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
        }

        offset = 0
        limit = 100

        while True:
            params = {"offset": offset, "limit": limit}
            res = requests.get(SMARTRECRUITERS_URL, params=params, headers=headers, timeout=15)
            res.raise_for_status()

            data = res.json()
            postings = data.get("content", [])
            if not postings:
                break

            for p in postings:
                job_id = p.get("id")
                title = p.get("name", "")
                loc_data = p.get("location", {})
                city = loc_data.get("city", "")
                country_code = loc_data.get("country", "")
                full_loc = loc_data.get("fullLocation") or f"{city}, {country_code}"

                is_india = (
                    country_code.lower() in ["in", "ind", "india"]
                    or "india" in full_loc.lower()
                    or any(c in city.lower() for c in ["chennai", "bengaluru", "bangalore", "hyderabad", "pune", "mumbai"])
                )

                apply_link = f"https://jobs.smartrecruiters.com/Freshworks/{job_id}"

                raw_jobs.append({
                    "job_id": f"freshworks-{job_id}",
                    "company": "Freshworks",
                    "title": title,
                    "location": full_loc,
                    "country": "India" if is_india else country_code or full_loc,
                    "apply_link": apply_link,
                    "source": "Freshworks SmartRecruiters",
                })

            total_found = data.get("totalFound", 0)
            offset += len(postings)
            if offset >= total_found or len(postings) < limit:
                break

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Freshworks: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_freshworks()
    print(m.summary_line())

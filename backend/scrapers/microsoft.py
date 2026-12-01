"""
Microsoft Careers Scraper.
Scrapes official positions from Microsoft Careers API (https://apply.careers.microsoft.com/api/pcsx/search).
Integrates with the centralized pipeline and filtering engine.
"""

import os
import sys
import time
import requests
from urllib.parse import urljoin
from typing import Optional, List, Dict, Any

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics
from filters import DEFAULT_SEARCH_QUERIES

BASE_URL = "https://apply.careers.microsoft.com/api/pcsx/search"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

LOCATIONS = [
    "India",
    "Bengaluru, India",
    "Hyderabad, India",
    "Noida, India",
    "Gurugram, India",
    "Mumbai, India",
    "Pune, India",
]


def extract_positions(data: Any) -> List[Dict[str, Any]]:
    if isinstance(data, dict):
        if "data" in data and isinstance(data["data"], dict):
            if "positions" in data["data"]:
                return data["data"]["positions"]
            if "jobs" in data["data"]:
                return data["data"]["jobs"]
        if "positions" in data:
            return data["positions"]
        if "jobs" in data:
            return data["jobs"]
    return []


def clean_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, (int, float)):
        return str(val)
    if isinstance(val, list):
        return " | ".join(clean_str(x) for x in val if x)
    if isinstance(val, dict):
        parts = []
        for k in ["city", "state", "region", "country", "name", "displayName", "location", "address"]:
            if k in val and val[k]:
                parts.append(clean_str(val[k]))
        return ", ".join(parts) if parts else ""
    return str(val).strip()


def scrape_microsoft(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Microsoft India career postings through the centralized pipeline."""
    if metrics is None:
        metrics = PipelineMetrics("Microsoft")

    seen_ids = set()
    raw_jobs: List[Dict[str, Any]] = []

    try:
        for loc in LOCATIONS:
            for q in DEFAULT_SEARCH_QUERIES:
                start = 0
                limit = 20
                max_pages_per_loc = 3

                for _ in range(max_pages_per_loc):
                    params = {
                        "domain": "microsoft.com",
                        "query": q,
                        "location": loc,
                        "start": start,
                        "num": limit,
                    }

                    try:
                        res = requests.get(BASE_URL, headers=HEADERS, params=params, timeout=15)
                        if res.status_code != 200:
                            break
                        data = res.json()
                        positions = extract_positions(data)
                        if not positions:
                            break

                        for pos in positions:
                            if not isinstance(pos, dict):
                                continue

                            job_id = clean_str(
                                pos.get("job_id") or pos.get("jobId") or pos.get("id") or
                                pos.get("position_id") or pos.get("display_job_id") or pos.get("requisitionId")
                            )
                            if not job_id or job_id in seen_ids:
                                continue
                            seen_ids.add(job_id)

                            title = clean_str(pos.get("title") or pos.get("jobTitle") or pos.get("positionTitle") or pos.get("name"))
                            if not title:
                                continue

                            location = clean_str(pos.get("location") or pos.get("locations") or pos.get("primaryLocation") or loc)
                            posted_date = clean_str(pos.get("posted_date") or pos.get("postedDate") or pos.get("datePosted") or pos.get("postingDate"))
                            apply_link = clean_str(pos.get("canonicalPositionUrl") or pos.get("positionUrl") or pos.get("url") or pos.get("externalApplyUrl"))
                            if apply_link and apply_link.startswith("/"):
                                apply_link = urljoin("https://apply.careers.microsoft.com", apply_link)
                            if not apply_link and job_id:
                                apply_link = f"https://apply.careers.microsoft.com/careers/job/{job_id}"

                            profession = clean_str(pos.get("profession") or pos.get("jobFamily"))
                            discipline = clean_str(pos.get("discipline"))
                            emp_type = clean_str(pos.get("employment_type") or pos.get("employmentType"))
                            desc = clean_str(pos.get("description") or pos.get("job_description"))

                            raw_jobs.append({
                                "job_id": f"ms-{job_id}",
                                "company": "Microsoft",
                                "title": title,
                                "location": location or "India",
                                "country": "India",
                                "experience_text": f"{profession} | {discipline} | {emp_type}".strip(" |"),
                                "apply_link": apply_link,
                                "posted_date": posted_date,
                                "description": desc,
                                "source": "Microsoft Careers",
                            })

                        start += limit
                        time.sleep(0.3)
                    except Exception as req_err:
                        print(f"Microsoft location '{loc}' query '{q}' warning: {req_err}")
                        break

        if raw_jobs:
            process_jobs_batch(raw_jobs, metrics)

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Microsoft: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_microsoft()
    print(m.summary_line())

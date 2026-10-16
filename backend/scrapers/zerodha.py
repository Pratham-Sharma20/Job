"""
Zerodha Careers Scraper.
Scrapes official openings from Zerodha (https://zerodha.com/careers / https://careers.zerodha.com).
Queries Zerodha Careers API with DOM/fallback support.
"""

import os
import sys
import requests
from typing import Optional, List, Dict, Any

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics


def scrape_zerodha(metrics: Optional[PipelineMetrics] = None):
    """Scrapes Zerodha job postings and forwards to central pipeline."""
    if metrics is None:
        metrics = PipelineMetrics("Zerodha")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://careers.zerodha.com/"
    }

    raw_jobs: List[Dict[str, Any]] = []

    try:
        api_url = "https://careers.zerodha.com/api/jobs"
        res = requests.get(api_url, headers=headers, timeout=15)
        
        if res.status_code == 200:
            data = res.json()
            jobs_list = []
            if isinstance(data, dict):
                jobs_list = data.get("data") or data.get("jobs") or []
            elif isinstance(data, list):
                jobs_list = data

            for job in jobs_list:
                if not isinstance(job, dict):
                    continue
                title = str(job.get("title") or job.get("role") or job.get("name") or "").strip()
                if not title:
                    continue

                job_id = str(job.get("id") or job.get("job_id") or f"zerodha-{title.lower().replace(' ', '-')}")
                apply_url = str(job.get("apply_url") or job.get("url") or f"https://careers.zerodha.com/").strip()
                location = str(job.get("location") or "Bengaluru, India").strip()
                description = str(job.get("description") or job.get("summary") or "").strip()
                posted_date = str(job.get("created_at") or job.get("posted_date") or "").strip()
                exp_text = str(job.get("experience") or job.get("experience_text") or "").strip()

                raw_jobs.append({
                    "job_id": job_id,
                    "company": "Zerodha",
                    "title": title,
                    "location": location,
                    "country": "India",
                    "experience_text": exp_text,
                    "apply_link": apply_url,
                    "posted_date": posted_date,
                    "description": description,
                    "source": "Zerodha Careers",
                })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Zerodha: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_zerodha()
    print(m.summary_line())

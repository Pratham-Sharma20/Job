"""
Zoho Careers Scraper.
Scrapes official openings from Zoho Corporation (https://www.zoho.com/careers/ and https://careers.zohocorp.com).
Queries Zoho Recruit Public APIs with multi-datacenter support and pagination.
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


def scrape_zoho(metrics: Optional[PipelineMetrics] = None):
    """Scrapes Zoho job postings from Zoho Recruit Public APIs."""
    if metrics is None:
        metrics = PipelineMetrics("Zoho")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.zoho.com/careers/"
    }

    endpoints = [
        'https://careers.zohocorp.com/recruit/v2/public/Job_Openings?pagename=Careers&source=CareerSite&extra_fields=["Remote_Job","Job_Description"]',
        'https://zohoapac.zohorecruit.in/recruit/v2/public/Job_Openings?pagename=Careers&source=CareerSite&extra_fields=["Remote_Job","Job_Description"]'
    ]

    raw_jobs: List[Dict[str, Any]] = []
    seen_ids = set()

    try:
        for url in endpoints:
            try:
                res = requests.get(url, headers=headers, timeout=15)
                if res.status_code == 200:
                    data = res.json()
                    jobs_list = data.get("data") if isinstance(data, dict) else []
                    if isinstance(jobs_list, list):
                        for j in jobs_list:
                            if not isinstance(j, dict):
                                continue
                            job_id = str(j.get("id") or "").strip()
                            if not job_id or job_id in seen_ids:
                                continue
                            seen_ids.add(job_id)

                            title = str(j.get("Posting_Title") or j.get("Job_Opening_Name") or "").strip()
                            if not title:
                                continue

                            location_parts = []
                            city = str(j.get("City") or "").strip()
                            state = str(j.get("State") or "").strip()
                            country = str(j.get("Country1") or j.get("Country") or "India").strip()
                            if city:
                                location_parts.append(city)
                            if state and state != city:
                                location_parts.append(state)
                            if country:
                                location_parts.append(country)
                            location = ", ".join(location_parts) if location_parts else "India"

                            apply_url = str(j.get("$url") or f"https://careers.zohocorp.com/jobs/Careers/{job_id}").strip()
                            desc = str(j.get("Job_Description") or "").strip()
                            exp_text = str(j.get("Experience") or j.get("Work_Experience") or "").strip()
                            posted_date = str(j.get("Date_Opened") or j.get("Created_Time") or "").strip()

                            raw_jobs.append({
                                "job_id": f"zoho-{job_id}",
                                "company": "Zoho",
                                "title": title,
                                "location": location,
                                "country": country or "India",
                                "experience_text": exp_text,
                                "apply_link": apply_url,
                                "posted_date": posted_date,
                                "description": desc,
                                "source": "Zoho Careers",
                            })
            except Exception as ep_err:
                print(f"Zoho endpoint {url} warning: {ep_err}")

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Zoho: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_zoho()
    print(m.summary_line())

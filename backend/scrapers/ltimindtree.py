"""
LTIMindtree Careers Scraper.
Queries LTIMindtree's official RippleHire career portal API
(ltimindtree.ripplehire.com) for Software Engineering and related technical roles in India.
"""

import json
import os
import sys
import requests
from typing import Optional

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

_SEARCH_URL = "https://ltimindtree.ripplehire.com/candidate/candidatejobsearch"
_PORTAL_TOKEN = "xviyQvbnyYZdGtozXoNm"
_BASE_PORTAL_URL = (
    f"https://ltimindtree.ripplehire.com/candidate/?token={_PORTAL_TOKEN}"
    "&lang=en&source=CAREERSITE"
)


def scrape_ltimindtree(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes LTIMindtree India openings from the official RippleHire career portal."""
    if metrics is None:
        metrics = PipelineMetrics("LTIMindtree")

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/javascript, */*; q=0.01",
        "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
        "Origin": "https://ltimindtree.ripplehire.com",
        "Referer": _BASE_PORTAL_URL,
    }

    seen_ids = set()
    page_size = 50
    max_pages = 8

    try:
        for page in range(max_pages):
            params_obj = {
                "page": page,
                "search": "*:*",
                "token": _PORTAL_TOKEN,
                "source": "CAREERSITE",
                "pagesize": page_size,
                "geo": "India",
            }
            payload = {
                "careerSiteUrlParams": json.dumps(params_obj, separators=(",", ":")),
                "lang": "en",
            }

            res = requests.post(_SEARCH_URL, headers=headers, data=payload, timeout=20)
            if res.status_code != 200:
                break

            data = res.json()
            jobs = data.get("jobVoList") or []
            if not jobs:
                break

            raw_jobs = []
            for job in jobs:
                job_seq = str(job.get("jobSeq") or job.get("jobCode") or "").strip()
                title = str(job.get("jobTitle") or "").strip()
                if not job_seq or not title or job_seq in seen_ids:
                    continue
                seen_ids.add(job_seq)

                city = str(job.get("locations") or "").strip()
                country = str(job.get("jobLocation") or "India").strip()
                if not city:
                    loc_str = country or "India"
                elif country and country.lower() not in city.lower():
                    loc_str = f"{city}, {country}"
                else:
                    loc_str = city

                raw_jobs.append({
                    "job_id": f"ltimindtree-{job_seq}",
                    "company": "LTIMindtree",
                    "title": title,
                    "location": loc_str,
                    "country": country or "India",
                    "experience_text": str(job.get("jobReqExp") or ""),
                    "min_exp": job.get("jobMinExp"),
                    "max_exp": job.get("jobMaxExp"),
                    "apply_link": f"{_BASE_PORTAL_URL}#detail/job/{job_seq}",
                    "posted_date": str(job.get("jobPostingDate") or ""),
                    "description": str(job.get("jobDesc") or "")[:500],
                    "source": "LTIMindtree Careers",
                })

            if raw_jobs:
                process_jobs_batch(raw_jobs, metrics)

            if len(jobs) < page_size:
                break

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping LTIMindtree: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_ltimindtree()
    print(m.summary_line())

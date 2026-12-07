"""
Accenture India Careers Scraper.
Queries Accenture's official Elastic job search API (accenture.com/in-en/careers)
for Software Engineering and related technical roles in India.
"""

import os
import sys
import requests
from typing import Optional

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics
from filters import DEFAULT_SEARCH_QUERIES

_FINDJOBS_URL = "https://www.accenture.com/api/accenture/elastic/findjobs"


def scrape_accenture(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Accenture India openings from the official Accenture Careers API."""
    if metrics is None:
        metrics = PipelineMetrics("Accenture")

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
        ),
        "Accept": "application/json, text/plain, */*",
        "Referer": "https://www.accenture.com/in-en/careers/jobsearch",
        "Origin": "https://www.accenture.com",
    }

    seen_ids = set()
    page_size = 50
    max_pages = 3

    try:
        for query in DEFAULT_SEARCH_QUERIES:
            for page in range(max_pages):
                payload = {
                    "startIndex": str(page * page_size),
                    "maxResultSize": str(page_size),
                    "jobKeyword": query,
                    "jobCountry": "India",
                    "jobLanguage": "en",
                    "countrySite": "in-en",
                    "sortBy": "1",
                    "searchType": "vectorSearch",
                    "enableQueryBoost": "true",
                    "minScore": "0.6",
                    "getFeedbackJudgmentEnabled": "true",
                    "useCleanEmbedding": "true",
                    "score": "true",
                    "totalHits": "true",
                    "debugQuery": "false",
                    "jobFilters": "[]",
                }

                try:
                    res = requests.post(
                        _FINDJOBS_URL, headers=headers, data=payload, timeout=20
                    )
                    if res.status_code != 200:
                        break

                    jobs = res.json().get("data") or []
                    if not jobs:
                        break

                    raw_jobs = []
                    for job in jobs:
                        req_id = str(
                            job.get("requisitionId") or job.get("guid") or ""
                        ).strip()
                        title = str(job.get("title") or "").strip()
                        if not req_id or not title or req_id in seen_ids:
                            continue
                        seen_ids.add(req_id)

                        locs = job.get("location") or []
                        if isinstance(locs, list):
                            loc_str = ", ".join(str(x).strip() for x in locs if str(x).strip())
                        else:
                            loc_str = str(locs or job.get("feedCity") or "").strip()
                        country = str(job.get("country") or "India").strip()
                        if not loc_str:
                            loc_str = country or "India"
                        elif country and country.lower() not in loc_str.lower():
                            loc_str = f"{loc_str}, {country}"

                        detail_url = str(job.get("jobDetailUrl") or "").replace("{0}", "in-en")
                        if not detail_url:
                            detail_url = f"https://www.accenture.com/in-en/careers/jobdetails?id={req_id}_en"

                        raw_jobs.append({
                            "job_id": f"accenture-{req_id}",
                            "company": "Accenture",
                            "title": title,
                            "location": loc_str,
                            "country": country,
                            "experience_text": str(job.get("yearsOfExperience") or ""),
                            "apply_link": detail_url,
                            "posted_date": str(job.get("updateDate") or ""),
                            "description": str(job.get("jobDescriptionClean") or "")[:500],
                            "source": "Accenture Careers",
                        })

                    if raw_jobs:
                        process_jobs_batch(raw_jobs, metrics)

                    if len(jobs) < page_size:
                        break

                except Exception as req_err:
                    print(f"Error fetching Accenture jobs for '{query}' page {page}: {req_err}")
                    break

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Accenture: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_accenture()
    print(m.summary_line())

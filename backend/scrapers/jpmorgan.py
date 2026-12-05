"""
JPMorgan Chase Careers Scraper.
Scrapes JPMorgan Oracle Cloud HCM Candidate Experience API for Software Engineering
and related technical roles in India.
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

_BASE_API = "https://jpmc.fa.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
_SITE_NUMBER = "CX_1001"


def scrape_jpmorgan(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes JPMorgan Chase India career postings via Oracle Cloud HCM API."""
    if metrics is None:
        metrics = PipelineMetrics("JPMorgan")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }

    seen_ids = set()

    try:
        for q in DEFAULT_SEARCH_QUERIES:
            offset = 0
            limit = 25
            max_results = 100

            while offset < max_results:
                url = (
                    f"{_BASE_API}?onlyData=true"
                    "&expand=requisitionList.workLocation"
                    f'&finder=findReqs;siteNumber={_SITE_NUMBER},limit={limit},offset={offset},keyword="{q}",location=India,sortBy=RELEVANCY'
                )
                try:
                    res = requests.get(url, headers=headers, timeout=15)
                    if res.status_code != 200:
                        break

                    data = res.json()
                    items = data.get("items", [])
                    if not items:
                        break

                    reqs = items[0].get("requisitionList", [])
                    if not reqs:
                        break

                    raw_jobs = []
                    for req in reqs:
                        req_id = str(req.get("Id") or "").strip()
                        if not req_id or req_id in seen_ids:
                            continue
                        seen_ids.add(req_id)

                        title = str(req.get("Title") or "").strip()
                        location = str(req.get("PrimaryLocation") or "India").strip()
                        posted_date = str(req.get("PostedDate") or "").strip()
                        desc = str(req.get("ShortDescriptionStr") or "").strip()
                        link = f"https://jpmc.fa.oraclecloud.com/hcmUI/CandidateExperience/en/sites/{_SITE_NUMBER}/job/{req_id}"

                        raw_jobs.append({
                            "job_id": f"jpmorgan-{req_id}",
                            "company": "JPMorgan",
                            "title": title,
                            "location": location,
                            "country": "India",
                            "experience_text": "",
                            "apply_link": link,
                            "posted_date": posted_date,
                            "description": desc[:500],
                            "source": "JPMorgan Careers",
                        })

                    if raw_jobs:
                        process_jobs_batch(raw_jobs, metrics)

                    total = items[0].get("TotalJobsCount", 0)
                    offset += limit
                    if offset >= total or len(reqs) < limit:
                        break

                except Exception as req_err:
                    print(f"Error fetching JPMorgan jobs for query '{q}' offset {offset}: {req_err}")
                    break

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping JPMorgan: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_jpmorgan()
    print(m.summary_line())

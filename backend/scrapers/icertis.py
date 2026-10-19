"""
Icertis Careers Scraper.
Scrapes Icertis Oracle Cloud HCM Candidate Experience REST API directly with error isolation.
"""

import os
import sys
import requests
from typing import Optional

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

ICERTIS_ORACLE_URL = (
    "https://iaaviz.fa.ocs.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
    "?onlyData=true&expand=requisitionList&finder=findReqs;siteNumber=Jobs-at-Icertis,limit=100"
)


def scrape_icertis(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Icertis requisitions from Oracle HCM with error isolation."""
    if metrics is None:
        metrics = PipelineMetrics("Icertis")

    raw_jobs = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "application/json",
            "ora-irc-cx-user-agent": "CX_APPLICANT",
        }

        res = requests.get(ICERTIS_ORACLE_URL, headers=headers, timeout=15)
        res.raise_for_status()

        data = res.json()
        items = data.get("items", [])
        requisitions = items[0].get("requisitionList", []) if items else []

        for req in requisitions:
            req_id = req.get("Id")
            title = req.get("Title", "")
            location = req.get("PrimaryLocation", "Pune, Maharashtra, India")
            country_code = str(req.get("PrimaryLocationCountry", "")).upper()

            is_india = (
                country_code in ["IN", "IND"]
                or "india" in location.lower()
                or "pune" in location.lower()
                or "mumbai" in location.lower()
            )

            apply_link = (
                f"https://iaaviz.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/Jobs-at-Icertis/requisitions/preview/{req_id}"
            )

            raw_jobs.append({
                "job_id": f"icertis-{req_id}",
                "company": "Icertis",
                "title": title,
                "location": location,
                "country": "India" if is_india else country_code or location,
                "apply_link": apply_link,
                "source": "Icertis Oracle HCM",
            })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Icertis: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_icertis()
    print(m.summary_line())

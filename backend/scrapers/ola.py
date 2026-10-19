"""
Ola Careers Scraper.
Scrapes Ola and Ola Electric openings via TurboHire REST API and career channels with failure isolation.
"""

import os
import sys
import requests
from bs4 import BeautifulSoup
from typing import Optional

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

OLA_ORG_ID = "e0c1eb37-eb7a-4ca4-bcc5-d59ce4ce9212"
TURBOHIRE_TOKEN_URL = "https://thapi.azurewebsites.net/api/token/noauth"
TURBOHIRE_JOBS_URL = f"https://thapi.azurewebsites.net/api/careerpagev2/filteredjobs?orgId={OLA_ORG_ID}&pageType=0"


def scrape_ola(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Ola openings with failure isolation and central batch processing."""
    if metrics is None:
        metrics = PipelineMetrics("Ola")

    raw_jobs = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://olacareers.turbohire.co/",
        }

        # 1. Fetch anonymous auth token from TurboHire
        token_res = requests.get(TURBOHIRE_TOKEN_URL, headers=headers, timeout=10)
        if token_res.status_code == 200:
            token = token_res.json().get("access_token")
            if token:
                api_headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                    "Referer": "https://olacareers.turbohire.co/",
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                }
                jobs_res = requests.post(TURBOHIRE_JOBS_URL, json={}, headers=api_headers, timeout=15)
                if jobs_res.status_code == 200:
                    data = jobs_res.json()
                    results = data.get("Result", [])
                    for j in results:
                        job_id = j.get("JobId") or j.get("Id") or str(abs(hash(j.get("Title", ""))))
                        title = j.get("Title", "")
                        location = j.get("Location") or "Bengaluru, Karnataka, India"
                        apply_url = f"https://olacareers.turbohire.co/job/publicjobs/{job_id}"

                        raw_jobs.append({
                            "job_id": f"ola-{job_id}",
                            "company": "Ola",
                            "title": title,
                            "location": location,
                            "country": "India" if any(k in location.lower() for k in ["india", "bangalore", "bengaluru"]) else location,
                            "apply_link": apply_url,
                            "source": "Ola TurboHire",
                        })

        # 2. Fallback check: olacabs.com/careers
        if not raw_jobs:
            c_res = requests.get("https://www.olacabs.com/careers", headers=headers, timeout=10)
            if c_res.status_code == 200:
                soup = BeautifulSoup(c_res.text, "html.parser")
                for a in soup.find_all("a", href=True):
                    href = a["href"]
                    if any(k in href.lower() for k in ["turbohire", "job", "career", "opening"]):
                        raw_jobs.append({
                            "job_id": f"ola-{abs(hash(href))}",
                            "company": "Ola",
                            "title": a.get_text(strip=True) or "Technology & Engineering Openings",
                            "location": "Bengaluru, Karnataka, India",
                            "country": "India",
                            "apply_link": href if href.startswith("http") else f"https://www.olacabs.com{href}",
                            "source": "Ola Careers",
                        })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Ola: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_ola()
    print(m.summary_line())

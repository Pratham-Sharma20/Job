"""
Nutanix Careers Scraper.
Scrapes Nutanix's official XML job feed (https://careers.nutanix.com/en/jobs/xml/?rss=true)
for Software Engineering and related technical roles in India.
"""

import os
import sys
import requests
import xml.etree.ElementTree as ET
from typing import Optional

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

_NUTANIX_XML_URL = "https://careers.nutanix.com/en/jobs/xml/?rss=true"


def scrape_nutanix(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Nutanix careers XML feed and forwards jobs to the central pipeline."""
    if metrics is None:
        metrics = PipelineMetrics("Nutanix")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/xml,text/xml,*/*;q=0.8",
    }

    try:
        res = requests.get(_NUTANIX_XML_URL, headers=headers, timeout=25)
        res.raise_for_status()

        root = ET.fromstring(res.text)
        jobs = root.findall(".//job")

        raw_jobs = []
        seen_ids = set()

        for job in jobs:
            req_id = (
                job.findtext("requisitionid")
                or job.findtext("apijobid")
                or job.findtext("referencenumber")
                or ""
            ).strip()
            url = (job.findtext("url") or "").strip()
            job_id = req_id or url
            if not job_id or job_id in seen_ids:
                continue
            seen_ids.add(job_id)

            title = (job.findtext("title") or "").strip()
            if not title:
                continue

            city = (job.findtext("city") or "").strip()
            state = (job.findtext("state") or "").strip()
            country = (job.findtext("country") or "").strip()
            location_parts = [p for p in [city, state, country] if p]
            location = ", ".join(location_parts)

            exp_level = (job.findtext("experienceLevel") or "").strip()
            posted_date = (job.findtext("date") or "").strip()
            desc = (job.findtext("description") or "").strip()

            raw_jobs.append({
                "job_id": f"nutanix-{job_id}",
                "company": "Nutanix",
                "title": title,
                "location": location,
                "country": country,
                "experience_text": exp_level,
                "apply_link": url,
                "posted_date": posted_date,
                "description": desc[:500],
                "source": "Nutanix Careers",
            })

        if raw_jobs:
            process_jobs_batch(raw_jobs, metrics)

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Nutanix: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_nutanix()
    print(m.summary_line())

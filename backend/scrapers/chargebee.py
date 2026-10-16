"""
Chargebee Careers Scraper.
Scrapes official openings from Chargebee Careers portal (https://jobs.chargebee.com).
Integrates with the centralized pipeline and filtering engine.
"""

import os
import sys
import requests
from bs4 import BeautifulSoup
from typing import Optional, List, Dict, Any

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics


def scrape_chargebee(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Chargebee jobs and forwards to the centralized pipeline."""
    if metrics is None:
        metrics = PipelineMetrics("Chargebee")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }

    raw_jobs: List[Dict[str, Any]] = []

    try:
        urls = [
            "https://jobs.chargebee.com/search/?createNewAlert=false&q=&locationsearch=India",
            "https://jobs.chargebee.com/search/?createNewAlert=false&q="
        ]

        seen_links = set()

        for search_url in urls:
            res = requests.get(search_url, headers=headers, timeout=15)
            if res.status_code != 200:
                continue

            soup = BeautifulSoup(res.text, "html.parser")
            rows = soup.find_all("tr", class_="data-row")

            for row in rows:
                title_el = row.find("a", class_="jobTitle-link")
                loc_el = row.find("span", class_="jobLocation")
                date_el = row.find("span", class_="jobDate")

                if not title_el:
                    continue

                title = title_el.get_text(strip=True)
                href = title_el.get("href", "")
                if not href:
                    continue

                apply_url = "https://jobs.chargebee.com" + href if not href.startswith("http") else href
                if apply_url in seen_links:
                    continue
                seen_links.add(apply_url)

                location = loc_el.get_text(strip=True) if loc_el else "India"
                posted_date = date_el.get_text(strip=True) if date_el else ""

                job_id = href.strip("/").split("/")[-1]
                if not job_id:
                    job_id = f"chargebee-{title.lower().replace(' ', '-')}"

                raw_jobs.append({
                    "job_id": f"chargebee-{job_id}",
                    "company": "Chargebee",
                    "title": title,
                    "location": location,
                    "country": "India" if "india" in location.lower() or "bengaluru" in location.lower() or "chennai" in location.lower() else "Remote",
                    "experience_text": "",
                    "apply_link": apply_url,
                    "posted_date": posted_date,
                    "description": "",
                    "source": "Chargebee Careers",
                })

        if raw_jobs:
            process_jobs_batch(raw_jobs, metrics)

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Chargebee: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_chargebee()
    print(m.summary_line())

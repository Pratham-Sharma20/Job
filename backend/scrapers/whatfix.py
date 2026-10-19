"""
Whatfix Careers Scraper.
Scrapes Whatfix Recruiterbox ATS job board directly for live tech and engineering roles.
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

WHATFIX_BOARD_URL = "https://whatfix101.recruiterbox.com/"


def scrape_whatfix(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Whatfix openings with error isolation and central batch processing."""
    if metrics is None:
        metrics = PipelineMetrics("Whatfix")

    raw_jobs = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        }
        res = requests.get(WHATFIX_BOARD_URL, headers=headers, timeout=15)
        res.raise_for_status()

        soup = BeautifulSoup(res.text, "html.parser")
        seen_links = set()

        for card in soup.find_all("div", class_="js-careers-page-job-list-item"):
            a = card.find("a", href=True)
            if not a:
                continue

            href = a["href"]
            if href in seen_links:
                continue
            seen_links.add(href)

            # Title
            title_el = a.select_one("h3.js-job-list-opening-name")
            title = title_el.get_text(strip=True) if title_el else a.get_text(strip=True)

            # Location
            loc_el = a.select_one("div.js-job-list-opening-loc")
            location = loc_el.get_text(" ", strip=True) if loc_el else "Bengaluru, India"

            job_suffix = href.strip("/").split("/")[-1]
            apply_link = href if href.startswith("http") else f"https://whatfix101.recruiterbox.com{href}"

            raw_jobs.append({
                "job_id": f"whatfix-{job_suffix}",
                "company": "Whatfix",
                "title": title,
                "location": location,
                "country": "India" if any(k in location.lower() for k in ["india", "bengaluru", "bangalore"]) else location,
                "apply_link": apply_link,
                "source": "Whatfix Recruiterbox",
            })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Whatfix: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_whatfix()
    print(m.summary_line())

"""
Jar Careers Scraper.
Scrapes Jar's careers portal on JazzHR (changejar.applytojob.com)
and processes jobs through the centralized pipeline.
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

JAR_URL = "https://changejar.applytojob.com/apply"


def scrape_jar(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Jar careers via JazzHR."""
    if metrics is None:
        metrics = PipelineMetrics("Jar")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    }

    try:
        res = requests.get(JAR_URL, headers=headers, timeout=15)
        res.raise_for_status()
        soup = BeautifulSoup(res.text, "html.parser")

        job_elements = soup.find_all("li", class_="list-group-item")
        raw_jobs = []

        for li in job_elements:
            a_tag = li.find("a")
            if not a_tag or not a_tag.get("href"):
                continue

            title = a_tag.text.strip()
            link = a_tag["href"].strip()

            ul = li.find("ul", class_="list-inline")
            loc_text = ul.text.strip() if ul else "Bengaluru, India"

            job_id = link.rstrip("/").split("/")[-2] if "/apply/" in link else link

            raw_jobs.append({
                "job_id": f"jar-{job_id}",
                "company": "Jar",
                "title": title,
                "location": loc_text,
                "country": "India",
                "apply_link": link,
                "source": "JazzHR",
            })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Jar: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_jar()
    print(m.summary_line())

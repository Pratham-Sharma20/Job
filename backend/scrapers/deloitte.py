"""
Deloitte Careers Scraper.
Scrapes Deloitte Avature Careers portal (https://apply.deloitte.com/en_US/careers/SearchJobs/India)
for Software Engineering and related technical roles in India.
"""

import os
import sys
import requests
from bs4 import BeautifulSoup
from typing import Optional

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

_DELOITTE_INDIA_URL = "https://apply.deloitte.com/en_US/careers/SearchJobs/India"


def scrape_deloitte(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Deloitte India openings via Avature Careers portal."""
    if metrics is None:
        metrics = PipelineMetrics("Deloitte")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    seen_ids = set()
    offset = 0
    page_size = 50
    max_offset = 250

    try:
        while offset < max_offset:
            url = f"{_DELOITTE_INDIA_URL}?jobOffset={offset}&jobRecordsPerPage={page_size}"
            res = requests.get(url, headers=headers, timeout=20)
            if res.status_code != 200:
                break

            soup = BeautifulSoup(res.text, "html.parser")
            articles = soup.select("article.article--result")
            if not articles:
                break

            raw_jobs = []
            for art in articles:
                link_el = art.select_one("a[href*='JobDetail']")
                if not link_el:
                    continue

                href = str(link_el.get("href") or "").strip()
                title = link_el.get_text(" ", strip=True)
                if not href or not title or title.lower() == "apply":
                    continue

                job_id = href.rstrip("/").split("/")[-1]
                if not job_id or job_id in seen_ids:
                    continue
                seen_ids.add(job_id)

                subtitle_el = art.select_one(".article__header__text__subtitle, .list-item-location, span.location")
                location = subtitle_el.get_text(" ", strip=True) if subtitle_el else "India"

                raw_jobs.append({
                    "job_id": f"deloitte-{job_id}",
                    "company": "Deloitte",
                    "title": title,
                    "location": location or "India",
                    "country": "India" if "india" in (location or "india").lower() else "",
                    "experience_text": "",
                    "apply_link": href,
                    "source": "Deloitte Careers",
                })

            if raw_jobs:
                process_jobs_batch(raw_jobs, metrics)

            if len(articles) < page_size:
                break
            offset += page_size

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Deloitte: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_deloitte()
    print(m.summary_line())

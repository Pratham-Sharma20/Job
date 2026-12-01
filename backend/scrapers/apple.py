"""
Apple Careers Scraper.
Scrapes official opportunities from Apple Careers (jobs.apple.com) via Playwright.
Integrates with the centralized pipeline and filtering engine.
"""

import os
import sys
from typing import Optional, List, Dict, Any

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics
from filters import DEFAULT_SEARCH_QUERIES


def scrape_apple(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Apple India Software Engineering and related technical roles."""
    if metrics is None:
        metrics = PipelineMetrics("Apple")

    from urllib.parse import quote_plus
    from playwright.sync_api import sync_playwright

    raw_jobs: List[Dict[str, Any]] = []
    seen_ids = set()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()

            for q in DEFAULT_SEARCH_QUERIES:
                page_num = 1
                max_pages = 3

                while page_num <= max_pages:
                    url = f"https://jobs.apple.com/en-in/search?search={quote_plus(q)}&location=india-INDC&page={page_num}"
                    try:
                        page.goto(url, wait_until="networkidle", timeout=25000)
                        page.wait_for_selector("div.job-list-item", timeout=8000)
                    except Exception:
                        break

                    rows = page.query_selector_all("div.job-list-item")
                    if not rows:
                        break

                    for row in rows:
                        title_el = row.query_selector("a.link-inline.t-intro")
                        if not title_el:
                            continue

                        title = title_el.inner_text().strip()
                        link = title_el.get_attribute("href") or ""
                        if link and not link.startswith("http"):
                            link = "https://jobs.apple.com" + link

                        date_el = row.query_selector("span.job-posted-date")
                        posted_date = date_el.inner_text().strip() if date_el else ""

                        location_el = row.query_selector("span[id^='search-store-name']") or row.query_selector("div.job-title-location span:not(.a11y)")
                        location = location_el.inner_text().strip() if location_el else "India"

                        job_id = f"apple-{title.lower().replace(' ', '-')}-{location.lower()}"
                        if job_id in seen_ids:
                            continue
                        seen_ids.add(job_id)

                        raw_jobs.append({
                            "job_id": job_id,
                            "company": "Apple",
                            "title": title,
                            "location": location,
                            "country": "India",
                            "experience_text": "",
                            "apply_link": link or url,
                            "posted_date": posted_date,
                            "description": "",
                            "source": "Apple Careers",
                        })

                    if len(rows) < 20:
                        break

                    page_num += 1

            browser.close()

        if raw_jobs:
            process_jobs_batch(raw_jobs, metrics)

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Apple: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_apple()
    print(m.summary_line())

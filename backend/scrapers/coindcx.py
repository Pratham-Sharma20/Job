"""
CoinDCX Careers Scraper.
Attempts scraping CoinDCX career portal with failure isolation.
"""

import os
import sys
from typing import Optional

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

COINDCX_URL = "https://coindcx.com/careers"


def scrape_coindcx(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes CoinDCX careers with failure isolation."""
    if metrics is None:
        metrics = PipelineMetrics("CoinDCX")

    from playwright.sync_api import sync_playwright

    raw_jobs = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            page.goto(COINDCX_URL, wait_until="domcontentloaded", timeout=15000)
            page.wait_for_timeout(3000)

            links = page.query_selector_all("a[href*='job'], a[href*='position'], div.job-card")
            for a in links:
                href = a.get_attribute("href") or COINDCX_URL
                text = a.inner_text().strip()
                if not text:
                    continue

                raw_jobs.append({
                    "job_id": f"coindcx-{abs(hash(text))}",
                    "company": "CoinDCX",
                    "title": text,
                    "location": "Bengaluru, India",
                    "country": "India",
                    "apply_link": href,
                    "source": "CoinDCX Careers",
                })

            browser.close()

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping CoinDCX: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_coindcx()
    print(m.summary_line())

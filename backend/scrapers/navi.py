"""
Navi Careers Scraper.
Scrapes Navi's career portal on TurboHire using Playwright.
"""

import os
import sys
from typing import Optional

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

NAVI_CAREERS_URL = "https://navi.turbohire.co/dashboardv2?orgId=3e818601-0baa-429c-b6f8-4b21903ae0e6&type=0"


def scrape_navi(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Navi careers via TurboHire portal."""
    if metrics is None:
        metrics = PipelineMetrics("Navi")

    from playwright.sync_api import sync_playwright

    raw_jobs = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(NAVI_CAREERS_URL, wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(4000)

            # Look for job card containers or rows
            job_rows = page.query_selector_all(".job-card, .career-job-card, div[class*='JobCard'], tr, div[role='row']")

            for row in job_rows:
                text = row.inner_text().strip()
                lines = [l.strip() for l in text.split("\n") if l.strip()]
                if not lines or len(lines) < 2:
                    continue

                title = lines[0]
                if any(x in title.lower() for x in ["job title", "department", "experience", "search"]):
                    continue

                loc = "Bengaluru, India"
                for l in lines[1:]:
                    if any(c in l.lower() for c in ["bengaluru", "bangalore", "mumbai", "india", "remote"]):
                        loc = l
                        break

                job_id = f"navi-{abs(hash(title))}"
                raw_jobs.append({
                    "job_id": job_id,
                    "company": "Navi",
                    "title": title,
                    "location": loc,
                    "country": "India",
                    "apply_link": NAVI_CAREERS_URL,
                    "source": "TurboHire",
                })

            browser.close()

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Navi: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_navi()
    print(m.summary_line())

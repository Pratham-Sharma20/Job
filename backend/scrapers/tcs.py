"""
TCS iBegin Careers Scraper.
Scrapes TCS official India careers portal (https://ibegin.tcsapps.com/candidate/next/en-IN/jobs)
via Playwright XHR interception for Software Engineering and related technical roles.
"""

import os
import sys
from typing import Optional, List, Dict, Any

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

_TCS_JOBS_URL = "https://ibegin.tcsapps.com/candidate/next/en-IN/jobs"
_KEYWORD_QUERY = "software engineer, software developer, backend, frontend, full stack, devops"


def scrape_tcs(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes TCS India openings from the official TCS iBegin careers portal."""
    if metrics is None:
        metrics = PipelineMetrics("TCS")

    from playwright.sync_api import sync_playwright

    collected: List[Dict[str, Any]] = []
    seen_ids = set()

    def _collect_payload(payload: Dict[str, Any]) -> None:
        for item in payload.get("content") or []:
            jid = str(item.get("id") or "").strip()
            title = str(item.get("title") or "").strip()
            if not jid or not title or jid in seen_ids:
                continue
            seen_ids.add(jid)

            loc = str(item.get("location") or "").strip()
            if not loc:
                loc = "India"
            elif "india" not in loc.lower():
                loc = f"{loc}, India"

            min_exp = item.get("minimumExperienceInYears")
            max_exp = item.get("maximumExperienceInYears")
            exp_text = ""
            if min_exp is not None and max_exp is not None:
                exp_text = f"{min_exp} - {max_exp} years"

            skills = item.get("skills") or []
            desc = f"Skills: {', '.join(str(s) for s in skills)}" if skills else ""

            collected.append({
                "job_id": f"tcs-{jid}",
                "company": "TCS",
                "title": title,
                "location": loc,
                "country": "India",
                "experience_text": exp_text,
                "min_exp": min_exp,
                "max_exp": max_exp,
                "apply_link": f"https://ibegin.tcsapps.com/candidate/next/en-IN/jobs/{jid}",
                "posted_date": str(item.get("applyBy") or ""),
                "description": desc,
                "source": "TCS iBegin",
            })

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
                )
            )
            page = context.new_page()

            def on_response(res):
                if "/search/jobs" in res.url and res.status == 200:
                    try:
                        data = res.json()
                        _collect_payload(data.get("payload") or {})
                    except Exception:
                        pass

            page.on("response", on_response)
            page.goto(_TCS_JOBS_URL, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(4000)

            search_input = page.query_selector("input#mat-input-0")
            if search_input:
                search_input.fill(_KEYWORD_QUERY)
                search_input.press("Enter")
                page.wait_for_timeout(3500)

            for _ in range(12):
                next_btn = page.query_selector("button[aria-label='Next page']")
                if not next_btn or next_btn.is_disabled():
                    break
                next_btn.click()
                page.wait_for_timeout(2000)

            browser.close()

        if collected:
            process_jobs_batch(collected, metrics)

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping TCS: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_tcs()
    print(m.summary_line())

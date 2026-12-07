"""
Tech Mahindra Careers Scraper.
Scrapes Tech Mahindra's official careers portal
(https://careers.techmahindra.com/Currentopportunity.aspx) via Playwright
for Software Engineering and related technical roles in India.
"""

import os
import re
import sys
from typing import Optional

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

_TM_URL = "https://careers.techmahindra.com/Currentopportunity.aspx"


def scrape_tech_mahindra(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Tech Mahindra India openings from the official Tech Mahindra careers portal."""
    if metrics is None:
        metrics = PipelineMetrics("Tech Mahindra")

    from playwright.sync_api import sync_playwright

    raw_jobs = []
    seen_ids = set()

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
            page.goto(_TM_URL, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(2000)

            accept_btn = page.query_selector("#onetrust-accept-btn-handler")
            if accept_btn:
                accept_btn.click()
                page.wait_for_timeout(800)

            country_select = page.query_selector("#ctl00_ContentPlaceHolder1_ddlCountry")
            if country_select:
                page.select_option("#ctl00_ContentPlaceHolder1_ddlCountry", value="IND")
                page.wait_for_timeout(800)

            search_btn = page.query_selector("#ctl00_ContentPlaceHolder1_btnFreeSearch")
            if search_btn:
                search_btn.click(force=True)
                page.wait_for_timeout(4500)

            cards = page.evaluate("""() => {
                const inputs = Array.from(document.querySelectorAll("input[id*='HdnJobCode']"));
                return inputs.map(inp => {
                    const card = inp.closest("tr, div.card, div.row, li, div");
                    const parentCard = card && card.parentElement && card.innerText.trim().length < 20
                        ? card.parentElement
                        : card;
                    return {
                        code: inp.value || "",
                        text: parentCard ? parentCard.innerText.trim() : ""
                    };
                });
            }""")

            browser.close()

        for card in cards:
            code = str(card.get("code") or "").strip()
            text = str(card.get("text") or "").strip()
            if not code or not text or code in seen_ids:
                continue
            seen_ids.add(code)

            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            title = ""
            for ln in lines:
                if ln.upper() in ("IT", "BPS"):
                    continue
                if ln.lower().startswith(("skill set", "experience", "location")):
                    continue
                title = ln
                break

            if not title:
                continue

            exp_match = re.search(r"Experience\s*:\s*([^\n]+)", text, re.I)
            loc_match = re.search(r"Location\s*:\s*([^\n]+)", text, re.I)
            skill_match = re.search(r"Skill Set\s*:\s*([^\n]+)", text, re.I)

            exp_text = exp_match.group(1).strip() if exp_match else ""
            loc_raw = loc_match.group(1).strip() if loc_match else ""
            skills = skill_match.group(1).strip() if skill_match else ""

            loc_str = loc_raw if loc_raw else "India"
            if loc_raw and "india" not in loc_raw.lower():
                # Keep city name; evaluate_job checks India city tokens too
                loc_str = loc_raw

            raw_jobs.append({
                "job_id": f"techmahindra-{code}",
                "company": "Tech Mahindra",
                "title": title,
                "location": loc_str,
                "country": "India" if "india" in loc_str.lower() else "",
                "experience_text": exp_text,
                "apply_link": f"{_TM_URL}?jobCode={code}",
                "description": f"Skills: {skills}" if skills else "",
                "source": "Tech Mahindra Careers",
            })

        if raw_jobs:
            process_jobs_batch(raw_jobs, metrics)

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Tech Mahindra: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_tech_mahindra()
    print(m.summary_line())

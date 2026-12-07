"""
Infosys India Careers Scraper.
Scrapes Infosys's official IBM Kenexa BrassRing career portal
(sjobs.brassring.com, partnerid=25633, siteid=5439) via Playwright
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

_INFOSYS_SEARCH_URL = (
    "https://sjobs.brassring.com/TGnewUI/Search/Home/HomeWithPreLoad"
    "?partnerid=25633&siteid=5439&PageType=searchResults&SearchType=linkquery&LinkID=0"
)
_INDIA_LOCATIONS = ["India", "Bangalore", "Bengaluru", "Hyderabad", "Pune", "Chennai"]


def scrape_infosys(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Infosys India openings from the official Infosys BrassRing portal."""
    if metrics is None:
        metrics = PipelineMetrics("Infosys")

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
            page.goto(_INFOSYS_SEARCH_URL, wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(4000)

            for loc_query in _INDIA_LOCATIONS:
                kw_input = page.query_selector("input[name='keyWordSearch']")
                loc_input = page.query_selector("input[name='locationSearch']")
                search_btn = page.query_selector("#clearResumeJobsBtn")
                if not loc_input or not search_btn:
                    break

                if kw_input:
                    kw_input.fill("")
                loc_input.fill(loc_query)
                search_btn.click(force=True)
                page.wait_for_timeout(3500)

                cards = page.evaluate("""() => {
                    const links = Array.from(document.querySelectorAll("a[href*='jobid=']"));
                    return links.map(a => {
                        const li = a.closest("li");
                        return {
                            linkText: a.innerText.trim(),
                            href: a.getAttribute("href") || "",
                            text: li ? li.innerText.trim() : ""
                        };
                    });
                }""")

                for card in cards:
                    href = str(card.get("href") or "").strip()
                    text = str(card.get("text") or "").strip()
                    link_text = str(card.get("linkText") or "").strip()
                    if not href:
                        continue

                    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
                    title = lines[0] if lines else link_text
                    if not title:
                        continue

                    m = re.search(r"jobid=(\d+)", href, re.I)
                    job_id = m.group(1) if m else str(abs(hash(href)))
                    if job_id in seen_ids:
                        continue
                    seen_ids.add(job_id)

                    loc = loc_query if loc_query != "India" else "India"
                    for line in lines[1:]:
                        if line == link_text or re.match(r"^\d+BR$", line):
                            continue
                        if any(
                            tok in line.lower()
                            for tok in (
                                "india", "bengaluru", "bangalore", "hyderabad", "pune",
                                "chennai", "mysore", "mysuru", "noida", "gurugram",
                                "mumbai", "trivandrum", "thiruvananthapuram", "bhubaneswar",
                                "kolkata", "indore", "mangalore", "mangaluru", "chandigarh",
                            )
                        ):
                            loc = line
                            break

                    raw_jobs.append({
                        "job_id": f"infosys-{job_id}",
                        "company": "Infosys",
                        "title": title,
                        "location": loc,
                        "country": "India",
                        "experience_text": "",
                        "apply_link": href,
                        "source": "Infosys Careers",
                    })

            browser.close()

        if raw_jobs:
            process_jobs_batch(raw_jobs, metrics)

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Infosys: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_infosys()
    print(m.summary_line())

"""
Google Careers Scraper.
Scrapes official positions from Google Careers portal via Playwright.
Integrates with the centralized pipeline and filtering engine.
"""

import os
import sys
import re
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from typing import Optional, List, Dict, Any

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

URL = "https://www.google.com/about/careers/applications/jobs/results?location=India&target_level=INTERN_AND_APPRENTICE&target_level=EARLY&employment_type=INTERN&employment_type=FULL_TIME"
BASE_CAREERS_URL = "https://www.google.com/about/careers/applications/"


def clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def extract_company(full_text: str) -> str:
    for company in ["Google", "YouTube", "Fitbit", "DeepMind", "Waymo", "Wing"]:
        if company in full_text:
            return company
    return "Google"


def extract_location(full_text: str) -> str:
    match = re.search(
        r"(Google|YouTube|Fitbit|DeepMind|Waymo|Wing)\s*\|\s*(.*?)(?=Minimum qualifications|Learn more|share|Copy link|Email a friend|$)",
        full_text,
        re.IGNORECASE,
    )
    if match:
        return clean_text(match.group(2))

    match = re.search(
        r"place\s+(.*?India(?:\s*;\s*.*?India)*(?:\s*;\s*\+\d+\s*more)?)\s+bar_chart",
        full_text,
        re.IGNORECASE,
    )
    if match:
        return clean_text(match.group(1))

    return "India"


def extract_min_qualifications(full_text: str) -> str:
    match = re.search(
        r"Minimum qualifications\s*(.*?)(?=Preferred qualifications|About the job|Responsibilities|Learn more|share|Copy link|Email a friend|$)",
        full_text,
        re.IGNORECASE,
    )
    return clean_text(match.group(1)) if match else ""


def get_job_link(card: Any, h3_tag: Any = None) -> str:
    links = card.find_all("a", href=True)
    for link in links:
        href = link["href"].strip()
        if not href or href == "#":
            continue
        if re.search(r"jobs/results/\d+", href):
            clean_href = href.split("?")[0]
            if clean_href.startswith("http://") or clean_href.startswith("https://"):
                return clean_href
            if clean_href.startswith("/"):
                return urljoin("https://www.google.com", clean_href)
            return urljoin(BASE_CAREERS_URL, clean_href)

    for link in links:
        if "Learn more about" in link.get("aria-label", ""):
            clean_href = link["href"].strip().split("?")[0]
            return urljoin(BASE_CAREERS_URL, clean_href)

    if h3_tag:
        parent_a = h3_tag.find_parent("a", href=True)
        if parent_a and parent_a.get("href"):
            return urljoin(BASE_CAREERS_URL, parent_a["href"].strip().split("?")[0])

    return URL


def scrape_google(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Google early career/intern jobs in India and forwards to pipeline."""
    if metrics is None:
        metrics = PipelineMetrics("Google")

    from playwright.sync_api import sync_playwright

    skip_titles = {
        "Locations", "Experience", "Skills & qualifications", "Degree",
        "Job types", "Organizations", "Sort by", "Search sidebar"
    }

    raw_jobs: List[Dict[str, Any]] = []
    seen = set()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page()
            page.goto(URL, wait_until="networkidle", timeout=30000)
            page.wait_for_timeout(2000)

            max_pages = 5
            for page_num in range(1, max_pages + 1):
                html = page.content()
                soup = BeautifulSoup(html, "html.parser")

                for h3 in soup.find_all("h3"):
                    title = clean_text(h3.get_text(" ", strip=True))
                    if not title or title in skip_titles:
                        continue

                    card = h3.find_parent("li") or h3.find_parent()
                    if not card:
                        continue

                    full_text = clean_text(card.get_text(" ", strip=True))
                    if "India" not in full_text:
                        continue

                    job_key = (title, extract_company(full_text), extract_location(full_text))
                    if job_key in seen:
                        continue
                    seen.add(job_key)

                    link = get_job_link(card, h3)
                    company = extract_company(full_text)
                    location = extract_location(full_text)
                    min_quals = extract_min_qualifications(full_text)

                    raw_jobs.append({
                        "job_id": link or f"google-{title.lower().replace(' ', '-')}",
                        "company": company,
                        "title": title,
                        "location": location,
                        "country": "India",
                        "experience_text": min_quals,
                        "apply_link": link,
                        "posted_date": "",
                        "description": min_quals,
                        "source": "Google Careers",
                    })

                # Check for next page
                next_btn = page.locator("button:has-text('navigate_next'), button[aria-label*='Next' i], a[aria-label*='Next' i]")
                if next_btn.count() > 0 and next_btn.first.is_enabled():
                    try:
                        next_btn.first.click()
                        page.wait_for_timeout(2500)
                    except Exception:
                        break
                else:
                    break

            browser.close()

        if raw_jobs:
            process_jobs_batch(raw_jobs, metrics)

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Google: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_google()
    print(m.summary_line())

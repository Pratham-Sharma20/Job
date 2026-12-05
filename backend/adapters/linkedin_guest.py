"""
LinkedIn Public Guest Jobs Adapter.
Fetches India job postings for a target company via LinkedIn's public guest
search endpoint and forwards them to the centralized pipeline.
"""

import time
import requests
from bs4 import BeautifulSoup
from urllib.parse import quote_plus
from typing import Optional, List
from pipeline import process_jobs_batch, PipelineMetrics

_GUEST_SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
_DEFAULT_ROLE_TERMS = [
    "software engineer",
    "software developer",
    "backend engineer",
    "frontend engineer",
    "full stack",
    "devops",
]


def scrape_linkedin_guest_company(
    company: str,
    match_tokens: Optional[List[str]] = None,
    search_terms: Optional[List[str]] = None,
    max_start: int = 30,
    metrics: Optional[PipelineMetrics] = None,
) -> PipelineMetrics:
    """Scrapes India jobs for a specific company via LinkedIn's public guest jobs API."""
    if metrics is None:
        metrics = PipelineMetrics(f"{company} (LinkedIn)")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    tokens = [t.lower() for t in (match_tokens or [company.lower()])]
    terms = search_terms or _DEFAULT_ROLE_TERMS
    seen_ids = set()
    slug_prefix = company.lower().replace(" ", "-")

    try:
        for term in terms:
            query = f"{company} {term}"
            start = 0

            while start < max_start:
                url = f"{_GUEST_SEARCH_URL}?keywords={quote_plus(query)}&location=India&start={start}"
                res = None
                for attempt in range(2):
                    try:
                        res = requests.get(url, headers=headers, timeout=15)
                        if res.status_code == 429:
                            time.sleep(2.0 * (attempt + 1))
                            continue
                        break
                    except Exception:
                        res = None
                        break

                if res is None or res.status_code != 200 or not res.text.strip():
                    break

                soup = BeautifulSoup(res.text, "html.parser")
                cards = soup.find_all("li")
                if not cards:
                    break

                raw_jobs = []
                for card in cards:
                    try:
                        title_el = card.find("h3", class_="base-search-card__title")
                        comp_el = card.find("h4", class_="base-search-card__subtitle")
                        loc_el = card.find("span", class_="job-search-card__location")
                        link_el = card.find("a", class_="base-card__full-link")

                        if not title_el or not link_el:
                            continue

                        company_text = comp_el.get_text(strip=True).lower() if comp_el else ""
                        if not any(tok in company_text for tok in tokens):
                            continue

                        title = title_el.get_text(strip=True)
                        href = link_el.get("href", "").split("?")[0]
                        location = loc_el.get_text(strip=True) if loc_el else "India"

                        job_id_part = href.rstrip("/").split("-")[-1]
                        if not job_id_part or job_id_part in seen_ids:
                            continue
                        seen_ids.add(job_id_part)

                        raw_jobs.append({
                            "job_id": f"{slug_prefix}-{job_id_part}",
                            "company": company,
                            "title": title,
                            "location": location,
                            "country": "India",
                            "experience_text": "",
                            "apply_link": href,
                            "source": f"{company} (LinkedIn)",
                        })
                    except Exception:
                        continue

                if raw_jobs:
                    process_jobs_batch(raw_jobs, metrics)

                start += 10
                time.sleep(0.6)

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping {company} via LinkedIn guest API: {e}")

    return metrics

"""
Workday Company Discovery Engine.
Extracts Workday career links from company career pages and registers candidates as PENDING.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from db import workday_companies_collection

from ..config import REQUEST_TIMEOUT
from .url_parser import parse_workday_url


def extract_workday_links(career_page_url: str, timeout: int = REQUEST_TIMEOUT) -> List[Dict[str, str]]:
    """
    Fetches a company's career page and extracts valid Workday portal configurations.
    """
    response = requests.get(
        career_page_url,
        timeout=timeout,
        headers={"User-Agent": "JobDiscoveryBot/1.0"},
    )
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    seen_urls = set()
    discovered: List[Dict[str, str]] = []

    for anchor in soup.find_all("a", href=True):
        link = urljoin(career_page_url, anchor["href"])
        hostname = (urlparse(link).hostname or "").lower()
        if "myworkdayjobs.com" not in hostname:
            continue
        try:
            parsed = parse_workday_url(link)
        except ValueError:
            continue
        if parsed["career_url"] not in seen_urls:
            seen_urls.add(parsed["career_url"])
            discovered.append(parsed)

    return discovered


def register_candidate_company(
    company_name: str,
    career_url: str,
    countries: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Parses a candidate Workday URL and registers it as PENDING (never ACTIVE)
    so it must pass verification before entering the scraping runner.
    """
    parsed = parse_workday_url(career_url)
    now_utc = datetime.now(timezone.utc)
    doc: Dict[str, Any] = {
        "company": company_name,
        **parsed,
        "countries": countries or ["India"],
        "status": "PENDING",
        "discovered_at": now_utc,
        "verified_at": None,
        "last_scraped_at": None,
        "last_successful_at": None,
        "last_error": None,
    }
    workday_companies_collection.update_one(
        {"career_url": doc["career_url"]},
        {"$setOnInsert": doc},
        upsert=True,
    )
    return doc

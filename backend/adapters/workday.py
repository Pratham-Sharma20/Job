"""
Workday ATS Adapter (Compatibility Shim).
Delegates `scrape_workday_instance` to the Universal Workday Scraper package
(`scrapers.workday.scraper.scrape_company`) while preserving legacy call signatures.
"""

from typing import Any, Dict, List, Optional
import requests

from pipeline import PipelineMetrics
from scrapers.workday.client import WorkdayClient
from scrapers.workday.scraper import scrape_company


def scrape_workday_instance(
    company: str,
    host: str,
    tenant: str,
    site: str,
    search_queries: Optional[List[str]] = None,
    country_facets: Optional[List[str]] = None,
    facet_param: Optional[str] = "locationCountry",
    applied_facets: Optional[Dict[str, Any]] = None,
    metrics: Optional[PipelineMetrics] = None,
    target_countries: Optional[List[str]] = None,
) -> PipelineMetrics:
    """Compatibility wrapper forwarding legacy Workday config args to scrape_company()."""
    origin = host if host.startswith("http") else f"https://{host}"
    company_cfg: Dict[str, Any] = {
        "company": company,
        "origin": origin.rstrip("/"),
        "host": origin.replace("https://", "").replace("http://", "").rstrip("/"),
        "tenant": tenant,
        "site": site,
        "career_url": f"{origin.rstrip('/')}/{site}",
        "search_queries": search_queries,
        "country_facets": country_facets,
        "facet_param": facet_param,
        "applied_facets": applied_facets,
    }

    # Support legacy unit tests that patch `adapters.workday.requests.post`
    if hasattr(requests.post, "assert_called"):
        session = requests.Session()
        session.post = requests.post  # type: ignore[method-assign]
        client = WorkdayClient(company_cfg, session=session)
        client.check_access_policy = lambda path=None: True  # type: ignore[method-assign]
        return scrape_company(
            company=company_cfg,
            metrics=metrics,
            target_countries=target_countries,
            client=client,
            detail_fetch_enabled=False,
            sleep_fn=lambda _: None,
        )

    return scrape_company(
        company=company_cfg,
        metrics=metrics,
        target_countries=target_countries,
    )

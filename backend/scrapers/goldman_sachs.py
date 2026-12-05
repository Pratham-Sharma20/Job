"""
Goldman Sachs Careers Scraper.
Scrapes Goldman Sachs Higher GraphQL API for Software Engineering and related
technical roles in India across all experience levels.
"""

import os
import sys
import requests
from typing import Optional

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

_GS_GRAPHQL_URL = "https://api-higher.gs.com/gateway/api/v1/graphql"
_GS_QUERY = (
    "query GetRoles($searchQueryInput: RoleSearchQueryInput!) { "
    "roleSearch(searchQueryInput: $searchQueryInput) { "
    "totalCount items { roleId jobTitle corporateTitle locations { city state country } externalSource { sourceId } } } }"
)


def scrape_goldman_sachs(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Goldman Sachs India postings via Higher GraphQL API."""
    if metrics is None:
        metrics = PipelineMetrics("Goldman Sachs")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

    seen_ids = set()
    page_size = 50
    page_number = 0
    max_pages = 10

    try:
        while page_number < max_pages:
            payload = {
                "operationName": "GetRoles",
                "variables": {
                    "searchQueryInput": {
                        "page": {"pageSize": page_size, "pageNumber": page_number},
                        "sort": {"sortStrategy": "RELEVANCE", "sortOrder": "DESC"},
                        "experiences": ["PROFESSIONAL", "EARLY_CAREER", "CAMPUS"],
                        "filters": [
                            {
                                "filterCategoryType": "LOCATION",
                                "filters": [{"filter": "India", "subFilters": []}],
                            }
                        ],
                    }
                },
                "query": _GS_QUERY,
            }

            res = requests.post(_GS_GRAPHQL_URL, json=payload, headers=headers, timeout=20)
            res.raise_for_status()
            data = res.json()

            role_search = (data.get("data") or {}).get("roleSearch") or {}
            items = role_search.get("items") or []
            total_count = role_search.get("totalCount") or 0

            if not items:
                break

            raw_jobs = []
            for item in items:
                role_id = str(item.get("roleId") or "").strip()
                if not role_id or role_id in seen_ids:
                    continue
                seen_ids.add(role_id)

                title = str(item.get("jobTitle") or "").strip()
                if not title:
                    continue

                locs = item.get("locations") or []
                loc_parts = []
                for loc in locs:
                    parts = [p for p in [loc.get("city"), loc.get("state"), loc.get("country")] if p]
                    if parts:
                        loc_parts.append(", ".join(parts))
                location_str = "; ".join(loc_parts) if loc_parts else "India"

                ext_src = item.get("externalSource") or {}
                source_id = str(ext_src.get("sourceId") or role_id).strip()
                apply_link = f"https://higher.gs.com/roles/{source_id}"
                corp_title = str(item.get("corporateTitle") or "").strip()

                raw_jobs.append({
                    "job_id": f"gs-{role_id}",
                    "company": "Goldman Sachs",
                    "title": title,
                    "location": location_str,
                    "country": "India",
                    "experience_text": "",
                    "apply_link": apply_link,
                    "description": f"Corporate Title: {corp_title}" if corp_title else "",
                    "source": "Goldman Sachs Higher",
                })

            if raw_jobs:
                process_jobs_batch(raw_jobs, metrics)

            page_number += 1
            if page_number * page_size >= total_count:
                break

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Goldman Sachs: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_goldman_sachs()
    print(m.summary_line())

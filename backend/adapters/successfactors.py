"""
SAP SuccessFactors RMK Adapter.
Queries the public SuccessFactors RMK v1/jobs search API for a configured
company career portal and forwards results to the centralized pipeline.
"""

import re
from typing import Optional, List, Dict, Any
import requests
from pipeline import process_jobs_batch, PipelineMetrics
from filters import DEFAULT_SEARCH_QUERIES


_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}


def _extract_csrf_token(html: str) -> str:
    """Extracts the CSRF token embedded in a SuccessFactors RMK search page."""
    match = re.search(r"csrfToken[\"']?\s*[:=]\s*[\"']([a-f0-9-]+)[\"']", html, re.I)
    if match:
        return match.group(1)
    fallback = re.search(
        r"([a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12})", html
    )
    return fallback.group(1) if fallback else ""


def _build_location(resp: Dict[str, Any]) -> str:
    """Extracts a clean India location string from a SuccessFactors job payload."""
    parts: List[str] = []

    city = resp.get("custprimecity") or resp.get("sfstd_jobLocation_obj")
    if isinstance(city, list):
        parts.extend(str(c).strip() for c in city if str(c).strip())
    elif city:
        parts.append(str(city).strip())

    short_loc = resp.get("jobLocationShort")
    if not parts and isinstance(short_loc, list) and short_loc:
        cleaned = re.sub(r"<[^>]+>", " ", str(short_loc[0])).strip()
        if cleaned:
            parts.append(cleaned)

    country_vals = resp.get("jobLocationCountry") or resp.get("custCountryRegion") or []
    if isinstance(country_vals, list) and country_vals:
        country_str = str(country_vals[0]).strip()
        if country_str and country_str.lower() not in " ".join(parts).lower():
            parts.append(country_str)

    return ", ".join(parts) if parts else "India"


def scrape_successfactors_site(
    company: str,
    host: str,
    location: str = "India",
    facet_filters: Optional[Dict[str, List[str]]] = None,
    search_queries: Optional[List[str]] = None,
    max_pages: int = 3,
    metrics: Optional[PipelineMetrics] = None,
) -> PipelineMetrics:
    """Scrapes India jobs from a SAP SuccessFactors RMK career portal."""
    if metrics is None:
        metrics = PipelineMetrics(f"{company} Careers")

    base = host.rstrip("/")
    queries = search_queries or DEFAULT_SEARCH_QUERIES
    facets = facet_filters or {}
    seen_ids = set()
    slug_prefix = company.lower().replace(" ", "-")

    try:
        session = requests.Session()
        init_res = session.get(f"{base}/search/?q=software", headers=_HEADERS, timeout=20)
        init_res.raise_for_status()
        csrf_token = _extract_csrf_token(init_res.text)

        post_headers = {
            **_HEADERS,
            "Content-Type": "application/json",
            "Referer": f"{base}/search/",
        }
        if csrf_token:
            post_headers["x-csrf-token"] = csrf_token

        for query in queries:
            for page in range(max_pages):
                payload = {
                    "locale": "en_US",
                    "pageNumber": page,
                    "sortBy": "",
                    "keywords": query,
                    "location": location,
                    "facetFilters": facets,
                    "brand": "",
                    "skills": [],
                    "categoryId": 0,
                    "alertId": "",
                    "rcmCandidateId": "",
                }

                try:
                    res = session.post(
                        f"{base}/services/recruiting/v1/jobs",
                        headers=post_headers,
                        json=payload,
                        timeout=20,
                    )
                    if res.status_code != 200:
                        break

                    results = res.json().get("jobSearchResult", [])
                    if not results:
                        break

                    raw_jobs = []
                    for entry in results:
                        resp = entry.get("response", {})
                        job_id = str(resp.get("id") or "").strip()
                        title = str(resp.get("unifiedStandardTitle") or "").strip()
                        url_title = str(
                            resp.get("unifiedUrlTitle") or resp.get("urlTitle") or ""
                        ).strip()

                        if not job_id or not title or job_id in seen_ids:
                            continue
                        seen_ids.add(job_id)

                        loc_str = _build_location(resp)
                        country_vals = (
                            resp.get("jobLocationCountry")
                            or resp.get("custCountryRegion")
                            or []
                        )
                        country = (
                            str(country_vals[0]).strip()
                            if isinstance(country_vals, list) and country_vals
                            else ("India" if "india" in loc_str.lower() else "")
                        )
                        apply_link = (
                            f"{base}/job/{url_title}/{job_id}-en_US"
                            if url_title
                            else f"{base}/search/?q={job_id}"
                        )

                        raw_jobs.append({
                            "job_id": f"{slug_prefix}-{job_id}",
                            "company": company,
                            "title": title,
                            "location": loc_str,
                            "country": country,
                            "experience_text": "",
                            "apply_link": apply_link,
                            "posted_date": str(resp.get("unifiedStandardStart") or ""),
                            "source": f"{company} Careers",
                        })

                    if raw_jobs:
                        process_jobs_batch(raw_jobs, metrics)

                    if len(results) < 10:
                        break

                except Exception as req_err:
                    print(f"Error fetching {company} SuccessFactors '{query}' p{page}: {req_err}")
                    break

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping {company} SuccessFactors: {e}")

    return metrics

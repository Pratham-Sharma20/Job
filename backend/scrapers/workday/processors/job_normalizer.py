"""
Workday Job Normalizer.
Maps Workday CXS listing + jobPostingInfo details into the central pipeline raw_job schema.
"""

import re
from typing import Any, Dict, Iterable, Optional

from bs4 import BeautifulSoup

from .experience_classifier import classify_experience
from .location_normalizer import normalize_location
from .title_matcher import classify_job_title, get_role_tier


def _strip_html(html_text: Optional[str]) -> str:
    if not html_text:
        return ""
    soup = BeautifulSoup(str(html_text), "html.parser")
    return re.sub(r"\s+", " ", soup.get_text(" ", strip=True)).strip()


_CATEGORY_PRIORITY = [
    "embedded",
    "security",
    "testing",
    "ai_ml",
    "data",
    "devops_sre",
    "fullstack",
    "backend",
    "frontend",
    "platform",
    "cloud",
    "software",
]


def _primary_category(categories: list) -> str:
    cat_set = set(categories)
    for cat in _CATEGORY_PRIORITY:
        if cat in cat_set:
            return cat
    return categories[0]
_CATEGORY_TO_TRACK = {
    "software": "Software Engineering",
    "backend": "Software Engineering",
    "frontend": "Software Engineering",
    "fullstack": "Software Engineering",
    "platform": "Software Engineering",
    "cloud": "Software Engineering",
    "devops_sre": "DevOps / SRE",
    "ai_ml": "AI / ML",
    "data": "Data Engineering",
    "testing": "QA / SDET",
    "security": "Security Engineering",
    "embedded": "Embedded & Firmware Engineering",
}


def normalize_workday_job(
    company_cfg: Dict[str, Any],
    listing: Dict[str, Any],
    details: Optional[Dict[str, Any]] = None,
    enabled_categories: Optional[Iterable[str]] = None,
    run_id: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Normalizes a Workday job listing + optional detail payload into the central pipeline's raw_job dict.
    Returns None if the job title does not match target engineering categories.
    """
    info = details or {}
    title = str(info.get("title") or listing.get("title") or "").strip()
    categories = classify_job_title(title, enabled_categories=enabled_categories)
    if not categories:
        return None

    external_path = str(listing.get("externalPath") or "").strip()
    bullet_fields = listing.get("bulletFields") or []
    verified_bullet_id = (
        bullet_fields[0]
        if (company_cfg.get("bullet_field_is_req_id") and bullet_fields)
        else ""
    )
    job_req_id = str(info.get("jobReqId") or verified_bullet_id or "").strip()

    tenant = str(company_cfg.get("tenant") or "").strip().lower()
    unique_suffix = job_req_id or external_path
    job_id = f"workday:{tenant}:{unique_suffix}" if tenant and unique_suffix else (unique_suffix or "")

    raw_description = info.get("jobDescription") or ""
    clean_description = _strip_html(raw_description)

    raw_location = str(info.get("location") or listing.get("locationsText") or "").strip()
    loc_data = normalize_location(raw_location)

    # If company config explicitly scopes to a single country (e.g., India facet), use as fallback
    country = loc_data["country"] or ""
    if not country and company_cfg.get("country_facets"):
        country = "India"

    exp_info = classify_experience(title, clean_description)

    origin = str(company_cfg.get("origin") or f"https://{company_cfg.get('host', '')}").rstrip("/")
    site = str(company_cfg.get("site") or "").strip("/")
    fallback_link = f"{origin}/{site}{external_path}" if origin and site and external_path else ""
    apply_link = str(info.get("externalUrl") or fallback_link).strip()

    primary_cat = _primary_category(categories)
    return {
        "job_id": job_id,
        "company": str(company_cfg.get("company") or "").strip(),
        "title": title,
        "location": loc_data["location"] or raw_location,
        "country": country,
        "apply_link": apply_link,
        "posted_date": str(info.get("startDate") or listing.get("postedOn") or "").strip(),
        "work_site": info.get("remoteType") or None,
        "employment_type": info.get("timeType") or None,
        "profession": primary_cat,
        "discipline": ", ".join(categories),
        "role_tier": get_role_tier(categories),
        "prevalidated_track": _CATEGORY_TO_TRACK.get(primary_cat, "Software Engineering"),
        "experience_level": exp_info["experience_level"],
        "experience_source": exp_info["experience_source"],
        "experience_confidence": exp_info["experience_confidence"],
        "experience_text": exp_info["experience_text"],
        "min_exp": exp_info["min_exp"],
        "max_exp": exp_info["max_exp"],
        "description": raw_description or None,
        "source": "Workday",
        "ats_tenant": tenant or None,
        "ats_career_site": site or None,
        "source_job_url": fallback_link or apply_link,
        "last_seen_run_id": run_id,
    }

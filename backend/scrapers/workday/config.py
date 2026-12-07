"""
Configuration for the Universal Workday Job Scraper.
All operational thresholds can be overridden via environment variables.
"""

import os
from typing import Any, Dict, List


def _env_int(name: str, default: int) -> int:
    val = os.environ.get(name)
    if val is None or not val.strip():
        return default
    try:
        return int(val)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    val = os.environ.get(name)
    if val is None or not val.strip():
        return default
    try:
        return float(val)
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    val = os.environ.get(name)
    if val is None or not val.strip():
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


PAGE_SIZE: int = _env_int("WORKDAY_PAGE_SIZE", 20)
MAX_JOBS_PER_COMPANY: int = _env_int("WORKDAY_MAX_JOBS_PER_COMPANY", 2000)
REQUEST_TIMEOUT: int = _env_int("WORKDAY_REQUEST_TIMEOUT", 20)
REQUEST_DELAY: float = _env_float("WORKDAY_REQUEST_DELAY", 2.0)
DETAIL_FETCH_ENABLED: bool = _env_bool("WORKDAY_DETAIL_FETCH_ENABLED", True)
EXPIRATION_GRACE_RUNS: int = _env_int("WORKDAY_EXPIRATION_GRACE_RUNS", 2)
MAX_WORKERS: int = _env_int("WORKDAY_MAX_WORKERS", 2)

# Explicit geographic scope so existing custom/ATS scrapers remain India-only.
# Supported workday geography_mode values:
#   - "INDIA": India only
#   - "SELECTED": Explicit target_countries list
#   - "GLOBAL": All recognized countries
#   - "GLOBAL_WITH_UNKNOWN": All recognized countries + unclassified/multi-location strings
SCRAPER_CONFIG: Dict[str, Any] = {
    "default_target_countries": ["India"],
    "workday": {
        "geography_mode": os.environ.get("WORKDAY_GEOGRAPHY_MODE", "GLOBAL_WITH_UNKNOWN").strip().upper(),
        "target_countries": [],
        "include_unknown_locations": _env_bool("WORKDAY_INCLUDE_UNKNOWN_LOCATIONS", True),
    },
}

TARGET_COUNTRIES: List[str] = list(SCRAPER_CONFIG["workday"]["target_countries"])  # type: ignore[index]

JOB_KEYWORDS: List[str] = [
    "software engineer",
    "software developer",
    "software development engineer",
    "swe",
    "sde",
    "backend engineer",
    "backend developer",
    "frontend engineer",
    "frontend developer",
    "full stack engineer",
    "full stack developer",
    "platform engineer",
    "cloud engineer",
    "devops engineer",
    "site reliability engineer",
    "systems engineer",
    "graduate software engineer",
    "associate software engineer",
    "software engineer intern",
    "developer intern",
]

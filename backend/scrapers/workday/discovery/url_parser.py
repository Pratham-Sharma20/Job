"""
Workday Career URL Parser.
Extracts tenant, pod, career site slug, and locale from verified Workday URLs.
"""

import re
from typing import Dict
from urllib.parse import urlparse


_HOST_PATTERN = re.compile(r"([a-zA-Z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com")
_LOCALE_PATTERN = re.compile(r"[a-z]{2}-[A-Z]{2}")


def parse_workday_url(career_url: str) -> Dict[str, str]:
    """
    Parses a Workday career portal URL into its canonical identifiers.

    Example:
        https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite
        -> origin, host, tenant='nvidia', pod='wd5', site='NVIDIAExternalCareerSite', locale='en-US'
    """
    if not career_url or not isinstance(career_url, str):
        raise ValueError("Career URL must be a non-empty string")

    parsed = urlparse(career_url.strip())
    if parsed.scheme != "https":
        raise ValueError("HTTPS is required")

    host = (parsed.hostname or "").lower()
    match = _HOST_PATTERN.fullmatch(host)
    if not match:
        raise ValueError(f"Invalid Workday career domain: {host or career_url}")

    tenant, pod = match.groups()
    parts = [part for part in parsed.path.split("/") if part]

    locale = "en-US"
    if parts and _LOCALE_PATTERN.fullmatch(parts[0]):
        locale = parts.pop(0)

    if not parts:
        raise ValueError("Career site slug missing from Workday URL")

    site = parts[0]
    origin = f"https://{host}"
    canonical_url = f"{origin}/{site}"

    return {
        "origin": origin,
        "host": host,
        "tenant": tenant,
        "pod": pod,
        "site": site,
        "locale": locale,
        "career_url": canonical_url,
    }

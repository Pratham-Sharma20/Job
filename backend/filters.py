"""
Centralized job-title filtering and classification module for Software Engineering
and related technical roles in India.

Experience requirements are NOT used as an exclusion criterion; experience fields
may still be extracted and stored as metadata by the pipeline.
"""

import re
from typing import Optional, Dict, Any, List


# Default reusable search queries for scrapers and ATS adapters that query by keyword
DEFAULT_SEARCH_QUERIES: List[str] = [
    "software engineer",
    "software developer",
    "software development engineer",
    "backend",
    "frontend",
    "full stack",
    "devops",
    "sde",
]


def normalize_title(title: str) -> str:
    """
    Normalizes a job title for consistent, case-insensitive matching across
    differences in capitalization, spacing, and punctuation.
    """
    text = str(title or "").strip().lower()
    if not text:
        return ""

    # Normalize common '.js' suffixes (e.g., Node.js -> nodejs, React.js -> reactjs)
    text = re.sub(r"\.js\b", "js", text)
    # Replace punctuation and separators with spaces
    text = re.sub(r"[-_/\\|(),.:;+&]+", " ", text)
    # Collapse whitespace
    return re.sub(r"\s+", " ", text).strip()


# Configurable Technical Role Regex Patterns (evaluated against normalized titles)
TECHNICAL_TRACKS: Dict[str, List[re.Pattern]] = {
    "Software Engineering": [
        re.compile(r"\bsoftware\s+enginee(r|ring)\b"),
        re.compile(r"\bsoftware\s+develop(er|ment\s+engineer)\b"),
        re.compile(r"\bsde(\s+(i|ii|iii|iv|1|2|3|4))?\b"),
        re.compile(r"\bswe(\s+(i|ii|iii|iv|1|2|3|4))?\b"),
        re.compile(r"\b(associate|junior|senior|sr|staff|principal|lead)\s+software\s+engineer\b"),
        re.compile(r"\b(associate|junior|senior|sr|staff|principal|lead)\s+software\s+developer\b"),
        re.compile(r"\bfull\s*stack\s+(engineer|developer)\b"),
        re.compile(r"\bback\s*end\s+(engineer|developer)\b"),
        re.compile(r"\bfront\s*end\s+(engineer|developer)\b"),
        re.compile(r"\bapplication\s+(engineer|developer)\b"),
        re.compile(r"\bsystems?\s+(software\s+)?(engineer|developer)\b"),
        re.compile(r"\bplatform\s+(engineer|developer)\b"),
        re.compile(r"\bproduct\s+(software\s+)?(engineer|developer)\b"),
        re.compile(r"\bweb\s+(engineer|developer)\b"),
        re.compile(r"\bapi\s+(engineer|developer)\b"),
        re.compile(r"\bcloud\s+(software\s+)?(engineer|developer)\b"),
        re.compile(r"\bjava\s+(software\s+)?(engineer|developer)\b"),
        re.compile(r"\bpython\s+(software\s+)?(engineer|developer)\b"),
        re.compile(r"\bnode\s*js\s+(software\s+)?(engineer|developer)\b"),
        re.compile(r"\breact(\s*js)?\s+(software\s+)?(engineer|developer)\b"),
        re.compile(r"\bmobile\s+(app(lication)?\s+)?(engineer|developer)\b"),
        re.compile(r"\bandroid\s+(engineer|developer)\b"),
        re.compile(r"\bios\s+(engineer|developer)\b"),
    ],
    "DevOps / SRE": [
        re.compile(r"\bdev\s*sec\s*ops\s+engineer\b"),
        re.compile(r"\bdevops\s+(engineer|developer)\b"),
        re.compile(r"\bsite\s+reliability\s+engineer\b"),
        re.compile(r"\bsre\b"),
    ],
    "QA / SDET": [
        re.compile(r"\bsdet\b"),
        re.compile(r"\bsoftware\s+development\s+engineer\s+in\s+test\b"),
        re.compile(r"\bsoftware\s+engineer\s+in\s+test\b"),
        re.compile(r"\b(qa|quality\s+assurance)\s+(automation\s+)?engineer\b"),
        re.compile(r"\b(test\s+automation|automation\s+test)\s+engineer\b"),
    ],
    "AI / ML": [
        re.compile(r"\bmachine\s+learning\s+engineer\b"),
        re.compile(r"\bml\s+engineer\b"),
        re.compile(r"\bai\s+engineer\b"),
        re.compile(r"\bartificial\s+intelligence\s+engineer\b"),
        re.compile(r"\bapplied\s+scientist\b"),
        re.compile(r"\bresearch\s+engineer\b"),
        re.compile(r"\bresearch\s+scientist\b"),
    ],
    "Data Engineering": [
        re.compile(r"\bdata\s+engineer\b"),
        re.compile(r"\bdata\s+platform\s+engineer\b"),
        re.compile(r"\bbig\s*data\s+engineer\b"),
    ],
}

# Non-engineering management / business roles that may contain words like "Software Engineering"
NON_ENGINEERING_ROLE_PATTERNS = [
    re.compile(r"\b(manager|director|vp|vice\s+president|head\s+of)\b"),
    re.compile(r"\b(recruiter|recruiting|talent\s+acquisition|human\s+resources|hr)\b"),
    re.compile(r"\b(sales|marketing|accountant|finance|legal|counsel)\b"),
]

# India Location keywords & hub tokens
INDIA_TOKENS = [
    "india", "ind", "bengaluru", "bangalore", "hyderabad", "chennai", "pune",
    "gurugram", "gurgaon", "noida", "mumbai", "delhi", "delhi ncr", "kolkata",
    "ahmedabad", "kochi", "cochin", "thiruvananthapuram", "trivandrum",
    "karnataka", "telangana", "tamil nadu", "maharashtra", "haryana",
    "uttar pradesh", "west bengal", "gujarat", "kerala",
]


_INDIA_LOCATION = re.compile(r"\b(?:" + "|".join(map(re.escape, INDIA_TOKENS)) + r")\b")


def classify_career_stage(title, employment_type="", min_exp=None):
    """Use explicit title and employment signals, keeping ambiguous jobs unclassified."""
    text = normalize_title(title)
    if re.search(r"\b(senior|sr|lead|principal|staff|architect|manager|director|head|ii|iii|iv)\b", text):
        return "Experienced"
    if re.search(r"\b(interns?|internships?|apprentice(?:ship)?)\b", text + " " + normalize_title(employment_type)):
        return "Internship"
    if min_exp is not None and min_exp > 2:
        return "Experienced"
    if re.search(r"\b(freshers?|trainees?|entry level|new grad(?:uate)?|graduate engineer|junior|jr|"
                 r"associate (?:software |data )?engineer|(?:sde|swe|engineer|developer) (?:i|1))\b", text):
        return "Entry level"
    return "Unspecified"


def is_india_location(location: str = "", country: str = "") -> bool:
    """Verifies that the job posting is located in India."""
    country_norm = str(country or "").strip().lower()
    if country_norm in ["india", "ind", "in"]:
        return True

    loc_norm = str(location or "").strip().lower()
    if not loc_norm:
        return False

    if loc_norm.upper().endswith(", IN") and not re.search(r"\b(indianapolis|fort wayne|bloomington)\b", loc_norm):
        return True

    return bool(_INDIA_LOCATION.search(loc_norm))


STARTUP_MODES = {"INDIA_OR_REMOTE", "REMOTE_FROM_INDIA"}


def india_eligibility(location, country="", work_site="", description=""):
    """Return eligibility and remote status for this posting, never the whole board."""
    location = location.lower()
    site = work_site.lower()
    evidence = location + " " + description.lower()
    if re.search(r"\b(?:except|excluding|excludes?|outside(?: of)?|not (?:available )?in|not hiring in)\s+india\b", evidence):
        return "INELIGIBLE", False
    remote = site == "remote" or bool(re.search(r"\b(remote|work from anywhere)\b", location))
    if site in {"hybrid", "onsite", "on-site"} or re.search(r"\b(?:non[- ]remote|no remote|not remote)\b", location):
        remote = False
    # A remote US option alongside an India office does not imply remote India.
    parts = re.split(r"[;|]", location)
    india = is_india_location(location, country)
    if india and remote and len(parts) > 1 and "remote" in location:
        remote = any(is_india_location(part) and "remote" in part for part in parts)
    if india:
        return "ELIGIBLE", remote
    if re.search(r"\b(us|usa|uk|eu|europe|canada|emea|united states)[ -]only\b", location):
        return "INELIGIBLE", remote
    words = set(re.findall(r"\w+", location.replace("work from anywhere", "anywhere")))
    if remote and words - {"remote"} in ({"worldwide"}, {"anywhere"}, {"global"}):
        restricted = re.search(r"\b(?:must (?:reside|live|be based|be located)|only (?:hiring|available) in|(?:us|usa|uk|eu|europe|canada|emea)[ -]only)\b", evidence)
        if not restricted and country.lower() in {"", "unknown"}:
            return "ELIGIBLE", True
    return ("UNKNOWN" if remote and not country else "INELIGIBLE"), remote


def is_location_in_target_countries(
    location: str = "",
    country: str = "",
    target_countries: Optional[List[str]] = None,
    geography_mode: Optional[str] = None,
    include_unknown_locations: bool = False,
) -> bool:
    """
    Verifies whether a job posting matches the allowed geographic scope.
    Supported geography_mode values:
      - "INDIA" (default): India only so existing custom and ATS scrapers remain unchanged.
      - "SELECTED": Explicit target_countries list.
      - "GLOBAL": All recognized countries (excludes unknown/unclassified locations).
      - "GLOBAL_WITH_UNKNOWN": All recognized countries plus unknown/unclassified locations.
    """
    mode = (geography_mode or "").strip().upper()
    if not mode:
        if target_countries is None:
            mode = "INDIA"
        elif "*" in target_countries:
            mode = "GLOBAL_WITH_UNKNOWN" if include_unknown_locations else "GLOBAL"
        else:
            mode = "SELECTED"

    if mode in STARTUP_MODES:
        status, remote = india_eligibility(location, country)
        return status == "ELIGIBLE" and (remote or mode == "INDIA_OR_REMOTE")

    if mode == "GLOBAL_WITH_UNKNOWN":
        return True

    if mode == "INDIA":
        return is_india_location(location, country)

    # Extract recognized countries from country field and/or location string
    recognized_countries: List[str] = []
    if country and str(country).strip():
        recognized_countries.append(str(country).strip())
    if is_india_location(location, country) and "India" not in recognized_countries:
        recognized_countries.append("India")

    try:
        from scrapers.workday.processors.location_normalizer import normalize_location
        loc_parsed = normalize_location(location)
        for c in loc_parsed.get("countries") or []:
            if c not in recognized_countries:
                recognized_countries.append(c)
    except ImportError:
        pass

    if mode == "GLOBAL":
        return bool(recognized_countries) or include_unknown_locations

    # mode == "SELECTED"
    allowed = target_countries if target_countries is not None else ["India"]
    allowed_lower = {c.strip().lower() for c in allowed if c and c.strip()}
    if any(c.lower() in allowed_lower for c in recognized_countries):
        return True
    return include_unknown_locations and not recognized_countries


def is_excluded_non_engineering_role(title: str) -> bool:
    """Returns True if the title is explicitly a management or non-engineering business role."""
    norm = normalize_title(title)
    if not norm:
        return True
    return any(pattern.search(norm) for pattern in NON_ENGINEERING_ROLE_PATTERNS)


def get_technical_track(title: str) -> Optional[str]:
    """Identifies the matching engineering track from a normalized job title."""
    norm = normalize_title(title)
    if not norm:
        return None
    for track, patterns in TECHNICAL_TRACKS.items():
        for pattern in patterns:
            if pattern.search(norm):
                return track
    return None


def is_target_job_title(title: str) -> bool:
    """Returns True if the job title matches a configured target engineering role."""
    if is_excluded_non_engineering_role(title):
        return False
    return get_technical_track(title) is not None


def evaluate_job(
    title: str,
    location: str = "",
    country: str = "",
    min_exp: Optional[float] = None,
    max_exp: Optional[float] = None,
    experience_text: str = "",
    target_countries: Optional[List[str]] = None,
    geography_mode: Optional[str] = None,
    include_unknown_locations: bool = False,
    prevalidated_track: Optional[str] = None,
    work_site: str = "",
    description: str = "",
) -> Dict[str, Any]:
    """
    Central qualification function for Software Engineering and related technical roles.
    Filters by configured geography_mode / target_countries (defaulting to India-only)
    and normalized job title; experience requirements are never used to exclude a matching role.

    Returns a dict with:
        valid: bool
        track: str or None
        reason: str (diagnostic code)
    """
    # 1. Geographic Gate
    if geography_mode in STARTUP_MODES:
        eligibility, remote = india_eligibility(location, country, work_site, description)
        if eligibility != "ELIGIBLE" or (geography_mode == "REMOTE_FROM_INDIA" and not remote):
            return {"valid": False, "track": None, "reason": "remote_unverified" if eligibility == "UNKNOWN" else "non_target_country"}
    elif not is_location_in_target_countries(
        location,
        country,
        target_countries=target_countries,
        geography_mode=geography_mode,
        include_unknown_locations=include_unknown_locations,
    ):
        is_default_india = (geography_mode is None or geography_mode.upper() == "INDIA") and (
            target_countries is None or target_countries == ["India"]
        )
        reason = "non_india" if is_default_india else "non_target_country"
        return {"valid": False, "track": None, "reason": reason}

    # 2. Non-Engineering / Management Exclusion Gate
    if is_excluded_non_engineering_role(title):
        return {"valid": False, "track": None, "reason": "non_technical"}

    # 3. Title-Based Technical Track Gate (supports pre-validated Workday categories)
    if prevalidated_track:
        return {"valid": True, "track": prevalidated_track, "reason": "valid_title"}

    track = get_technical_track(title)
    if not track and geography_mode in STARTUP_MODES:
        # Some technical internships omit "engineer" or use "engineering".
        normalized = normalize_title(title)
        if re.search(r"\b(?:machine learning|ml|research engineering|agentic ai) intern(?:ship)?\b"
                     r"|\bintern(?:ship)? (?:agentic ai|machine learning)\b", normalized):
            track = "AI / ML"
        elif re.search(r"\banalytics engineer(?:ing)? intern(?:ship)?\b", normalized):
            track = "Data Engineering"
    if not track:
        return {"valid": False, "track": None, "reason": "non_technical"}

    return {"valid": True, "track": track, "reason": "valid_title"}

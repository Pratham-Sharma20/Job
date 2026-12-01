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


def is_india_location(location: str = "", country: str = "") -> bool:
    """Verifies that the job posting is located in India."""
    country_norm = str(country or "").strip().lower()
    if country_norm in ["india", "ind", "in"]:
        return True

    loc_norm = str(location or "").strip().lower()
    if not loc_norm:
        return False

    if loc_norm.upper().endswith("IND") or loc_norm.upper().endswith(", IN"):
        return True

    return any(token in loc_norm for token in INDIA_TOKENS)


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
) -> Dict[str, Any]:
    """
    Central qualification function for Software Engineering and related technical roles in India.
    Filters strictly by geography and normalized job title; experience requirements are
    never used to exclude a matching role.

    Returns a dict with:
        valid: bool
        track: str or None
        reason: str (diagnostic code)
    """
    # 1. Geographic Gate
    if not is_india_location(location, country):
        return {"valid": False, "track": None, "reason": "non_india"}

    # 2. Non-Engineering / Management Exclusion Gate
    if is_excluded_non_engineering_role(title):
        return {"valid": False, "track": None, "reason": "non_technical"}

    # 3. Title-Based Technical Track Gate
    track = get_technical_track(title)
    if not track:
        return {"valid": False, "track": None, "reason": "non_technical"}

    return {"valid": True, "track": track, "reason": "valid_title"}

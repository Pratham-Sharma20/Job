"""
Configurable Job Title Matcher for Software Engineering & Related Roles.
Uses word-boundary regex for abbreviations (SWE, SDE, SRE) and excludes non-engineering roles.
"""

import re
from typing import Dict, Iterable, List, Optional


JOB_CATEGORIES: Dict[str, List[re.Pattern]] = {
    "software": [
        re.compile(r"\bsoftware\s+enginee(r|ring)\b", re.IGNORECASE),
        re.compile(r"\bsoftware\s+develop(er|ment\s+engineer)\b", re.IGNORECASE),
        re.compile(r"\bapplication\s+(developer|engineer)\b", re.IGNORECASE),
        re.compile(r"\bproduct\s+(software\s+)?(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\bswe(\s+(i|ii|iii|iv|1|2|3|4))?\b", re.IGNORECASE),
        re.compile(r"\bsde(\s+(i|ii|iii|iv|1|2|3|4))?\b", re.IGNORECASE),
        re.compile(r"\bprogrammer\b", re.IGNORECASE),
    ],
    "backend": [
        re.compile(r"\bback\s*-?\s*end\s+(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\bserver\s*-?\s*side\s+(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\bjava\s+(software\s+)?(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\bpython\s+(software\s+)?(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\bapi\s+(engineer|developer)\b", re.IGNORECASE),
    ],
    "frontend": [
        re.compile(r"\bfront\s*-?\s*end\s+(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\bui\s+(developer|engineer)\b", re.IGNORECASE),
        re.compile(r"\bweb\s+(engineer|developer)\b", re.IGNORECASE),
    ],
    "fullstack": [
        re.compile(r"\bfull\s*-?\s*stack\s+(engineer|developer)\b", re.IGNORECASE),
    ],
    "platform": [
        re.compile(r"\bplatform\s+(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\binfrastructure\s+(developer|engineer)\b", re.IGNORECASE),
        re.compile(r"\bsystems?\s+(software\s+)?(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\bdistributed\s+systems\s+(engineer|developer)\b", re.IGNORECASE),
    ],
    "cloud": [
        re.compile(r"\bcloud\s+(software\s+)?(engineer|developer)\b", re.IGNORECASE),
    ],
    "devops_sre": [
        re.compile(r"\bdev\s*sec\s*ops\s+(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\bdevops\s+(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\bsite\s+reliability\s+engineer\b", re.IGNORECASE),
        re.compile(r"\bsre\b", re.IGNORECASE),
    ],
    "ai_ml": [
        re.compile(r"\bmachine\s+learning\s+(engineer|scientist)\b", re.IGNORECASE),
        re.compile(r"\bml\s+engineer\b", re.IGNORECASE),
        re.compile(r"\bai\s+engineer\b", re.IGNORECASE),
        re.compile(r"\bapplied\s+scientist\b", re.IGNORECASE),
    ],
    "data": [
        re.compile(r"\bdata\s+engineer\b", re.IGNORECASE),
        re.compile(r"\bbig\s*data\s+engineer\b", re.IGNORECASE),
        re.compile(r"\bdata\s+platform\s+engineer\b", re.IGNORECASE),
    ],
    "testing": [
        re.compile(r"\bsdet\b", re.IGNORECASE),
        re.compile(r"\bqa\s+automation\s+engineer\b", re.IGNORECASE),
        re.compile(r"\bsoftware\s+(development\s+)?engineer\s+in\s+test\b", re.IGNORECASE),
        re.compile(r"\btest\s+automation\s+engineer\b", re.IGNORECASE),
    ],
    "security": [
        re.compile(r"\bapplication\s+security\s+engineer\b", re.IGNORECASE),
        re.compile(r"\bsecurity\s+software\s+engineer\b", re.IGNORECASE),
    ],
    "embedded": [
        re.compile(r"\bembedded\s+(software\s+)?(engineer|developer)\b", re.IGNORECASE),
        re.compile(r"\bfirmware\s+(software\s+)?(engineer|developer)\b", re.IGNORECASE),
    ],
}

CORE_SWE_CATEGORIES: List[str] = [
    "software",
    "backend",
    "frontend",
    "fullstack",
    "platform",
    "cloud",
    "devops_sre",
    "ai_ml",
]

ALL_ENGINEERING_CATEGORIES: List[str] = list(JOB_CATEGORIES.keys())

_EXCLUDED_ROLE_PATTERN = re.compile(
    r"\b(manager|director|vp|vice\s+president|head\s+of|recruiter|recruiting|talent\s+acquisition|human\s+resources|sales|marketing|accountant|finance|legal|counsel)\b",
    re.IGNORECASE,
)


def classify_job_title(
    title: str,
    enabled_categories: Optional[Iterable[str]] = None,
) -> List[str]:
    """
    Returns matching engineering categories for a job title, or [] if unrelated/excluded.
    """
    if not title or not isinstance(title, str):
        return []

    cleaned = re.sub(r"[-_/\\|(),.:;+&]+", " ", title.strip())
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned or _EXCLUDED_ROLE_PATTERN.search(cleaned):
        return []

    allowed = set(enabled_categories) if enabled_categories is not None else set(ALL_ENGINEERING_CATEGORIES)
    matched: List[str] = []
    for category, patterns in JOB_CATEGORIES.items():
        if category not in allowed:
            continue
        if any(pattern.search(cleaned) for pattern in patterns):
            matched.append(category)
    return matched


def get_role_tier(categories: Iterable[str]) -> str:
    """
    Distinguishes Core Software Engineering roles from Extended Technical Engineering roles.
    """
    cats = set(categories or [])
    if cats & set(CORE_SWE_CATEGORIES):
        return "CORE_SWE"
    return "EXTENDED_ENGINEERING"

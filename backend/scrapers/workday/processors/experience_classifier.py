"""
Experience Level Classifier with Title Precedence, Min/Max Range Extraction,
and explicit provenance/confidence metadata.
"""

import re
from typing import Any, Dict, Optional, Tuple


_RANGE_PATTERN = re.compile(
    r"(\d+(?:\.\d+)?)\s*(?:-|to|–)\s*(\d+(?:\.\d+)?)\s*(?:\+?\s*(?:years?|yrs?))?",
    re.IGNORECASE,
)
_PLUS_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*\+\s*(?:years?|yrs?)", re.IGNORECASE)
_SINGLE_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*(?:years?|yrs?)", re.IGNORECASE)

_INTERN_PATTERN = re.compile(r"\b(intern|internship|co-op|coop)\b", re.IGNORECASE)
_ENTRY_PATTERN = re.compile(r"\b(graduate|new\s+grad|fresher|entry\s+level)\b", re.IGNORECASE)
_JUNIOR_PATTERN = re.compile(r"\b(junior|jr|associate|engineer\s+i|sde\s*i|swe\s*i|sde\s*1|swe\s*1)\b", re.IGNORECASE)
_SENIOR_PATTERN = re.compile(r"\b(senior|sr|staff|principal|lead|architect|distinguished)\b", re.IGNORECASE)


def extract_experience_range(text: str) -> Tuple[Optional[float], Optional[float], str]:
    """Extracts (min_exp, max_exp, raw_snippet) from text."""
    if not text:
        return None, None, ""

    m_range = _RANGE_PATTERN.search(text)
    if m_range:
        return float(m_range.group(1)), float(m_range.group(2)), m_range.group(0).strip()

    m_plus = _PLUS_PATTERN.search(text)
    if m_plus:
        return float(m_plus.group(1)), None, m_plus.group(0).strip()

    m_single = _SINGLE_PATTERN.search(text)
    if m_single:
        val = float(m_single.group(1))
        return val, val, m_single.group(0).strip()

    return None, None, ""


def _classify_from_years(min_exp: Optional[float], max_exp: Optional[float]) -> Optional[str]:
    ref = min_exp if min_exp is not None else max_exp
    if ref is None:
        return None
    if ref == 0:
        return "ENTRY_LEVEL"
    if ref <= 2:
        return "JUNIOR"
    if ref >= 5:
        return "SENIOR"
    return "MID"


def classify_experience(title: str, description: str = "") -> Dict[str, Any]:
    """
    Classifies experience level with title precedence and preserves extracted year ranges
    plus provenance (experience_source, experience_confidence).
    """
    title_str = str(title or "")
    desc_str = str(description or "")
    combined = f"{title_str} {desc_str}"

    min_exp, max_exp, exp_text = extract_experience_range(desc_str)
    if min_exp is None and max_exp is None:
        min_exp, max_exp, exp_text = extract_experience_range(title_str)

    # 1. Title-based classification takes precedence
    if _INTERN_PATTERN.search(title_str):
        return {
            "experience_level": "INTERNSHIP",
            "experience_source": "TITLE",
            "experience_confidence": "HIGH",
            "min_exp": 0.0 if min_exp is None else min_exp,
            "max_exp": 0.0 if max_exp is None else max_exp,
            "experience_text": exp_text or "Internship",
        }
    if _ENTRY_PATTERN.search(title_str):
        return {
            "experience_level": "ENTRY_LEVEL",
            "experience_source": "TITLE",
            "experience_confidence": "HIGH",
            "min_exp": 0.0 if min_exp is None else min_exp,
            "max_exp": 1.0 if max_exp is None else max_exp,
            "experience_text": exp_text or "Entry Level",
        }
    if _JUNIOR_PATTERN.search(title_str):
        return {
            "experience_level": "JUNIOR",
            "experience_source": "TITLE",
            "experience_confidence": "HIGH",
            "min_exp": min_exp,
            "max_exp": max_exp,
            "experience_text": exp_text or "Junior",
        }
    if _SENIOR_PATTERN.search(title_str):
        return {
            "experience_level": "SENIOR",
            "experience_source": "TITLE",
            "experience_confidence": "HIGH",
            "min_exp": min_exp,
            "max_exp": max_exp,
            "experience_text": exp_text or "Senior",
        }

    # 2. Fallback to numeric years extracted from description
    by_years = _classify_from_years(min_exp, max_exp)
    if by_years:
        return {
            "experience_level": by_years,
            "experience_source": "DESCRIPTION_RANGE",
            "experience_confidence": "MEDIUM",
            "min_exp": min_exp,
            "max_exp": max_exp,
            "experience_text": exp_text,
        }

    # 3. Fallback to description keywords
    if _INTERN_PATTERN.search(combined):
        return {
            "experience_level": "INTERNSHIP",
            "experience_source": "DESCRIPTION_KEYWORD",
            "experience_confidence": "MEDIUM",
            "min_exp": 0.0,
            "max_exp": 0.0,
            "experience_text": exp_text or "Internship",
        }
    if _ENTRY_PATTERN.search(combined):
        return {
            "experience_level": "ENTRY_LEVEL",
            "experience_source": "DESCRIPTION_KEYWORD",
            "experience_confidence": "MEDIUM",
            "min_exp": 0.0,
            "max_exp": 1.0,
            "experience_text": exp_text or "Entry Level",
        }

    return {
        "experience_level": "UNKNOWN",
        "experience_source": "DEFAULT",
        "experience_confidence": "LOW",
        "min_exp": min_exp,
        "max_exp": max_exp,
        "experience_text": exp_text,
    }

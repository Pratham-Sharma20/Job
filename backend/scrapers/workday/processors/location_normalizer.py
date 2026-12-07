"""
Location Normalizer for Workday Job Postings.
Extracts canonical country names when explicitly present without guessing from city names.
Handles multi-location strings by returning all recognized countries and primary country.
"""

import re
from typing import Any, Dict, List, Optional


COUNTRY_ALIASES: Dict[str, str] = {
    "india": "India",
    "ind": "India",
    "united states": "United States",
    "united states of america": "United States",
    "usa": "United States",
    "u.s.a.": "United States",
    "u.s.": "United States",
    "us": "United States",
    "united kingdom": "United Kingdom",
    "uk": "United Kingdom",
    "great britain": "United Kingdom",
    "england": "United Kingdom",
    "canada": "Canada",
    "germany": "Germany",
    "deutschland": "Germany",
    "singapore": "Singapore",
    "australia": "Australia",
    "france": "France",
    "japan": "Japan",
    "switzerland": "Switzerland",
    "netherlands": "Netherlands",
    "the netherlands": "Netherlands",
    "ireland": "Ireland",
    "israel": "Israel",
    "poland": "Poland",
    "spain": "Spain",
    "italy": "Italy",
    "sweden": "Sweden",
    "norway": "Norway",
    "denmark": "Denmark",
    "finland": "Finland",
    "belgium": "Belgium",
    "austria": "Austria",
    "brazil": "Brazil",
    "mexico": "Mexico",
    "south korea": "South Korea",
    "korea": "South Korea",
    "china": "China",
    "taiwan": "Taiwan",
    "united arab emirates": "United Arab Emirates",
    "uae": "United Arab Emirates",
    "new zealand": "New Zealand",
    "romania": "Romania",
    "czech republic": "Czech Republic",
    "czechia": "Czech Republic",
    "portugal": "Portugal",
    "costa rica": "Costa Rica",
    "philippines": "Philippines",
    "malaysia": "Malaysia",
    "indonesia": "Indonesia",
    "vietnam": "Vietnam",
}


def normalize_location(location: Optional[str]) -> Dict[str, Any]:
    """
    Cleans location whitespace and extracts canonical country (and countries list
    for multi-location strings) if explicitly mentioned.
    Does not guess country from city names alone.
    """
    if not location:
        return {"location": None, "country": None, "countries": []}

    cleaned = re.sub(r"\s+", " ", str(location)).strip()
    if not cleaned:
        return {"location": None, "country": None, "countries": []}

    lowered = cleaned.lower()
    matched_countries: List[str] = []
    for alias, canonical in COUNTRY_ALIASES.items():
        if re.search(rf"(?:^|[\s,/\-;])({re.escape(alias)})(?:$|[\s,/\-;])", lowered):
            if canonical not in matched_countries:
                matched_countries.append(canonical)

    primary = matched_countries[0] if matched_countries else None
    return {
        "location": cleaned,
        "country": primary,
        "countries": matched_countries,
    }

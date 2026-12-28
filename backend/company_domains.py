"""
Domain categorization and secondary company-level filtering for scraped companies.
"""

from companies import COMPANIES
from typing import Dict, List, Optional, Iterable, Any

COMPANY_DOMAINS: Dict[str, List[str]] = {
    "Big Tech & Global Product": [
        "Google", "Microsoft", "Amazon", "Meta", "Apple", "Adobe", "Atlassian",
        "Uber", "LinkedIn", "Netflix", "Zoom", "Intuit", "ServiceNow",
        "Salesforce", "Oracle", "Cisco", "SAP",
    ],
    "Fintech, Quant & Finance": [
        "JPMorgan", "Goldman Sachs", "Bloomberg", "Visa", "Mastercard", "PayPal",
        "Stripe", "Razorpay", "PhonePe", "CRED", "Paytm", "FiMoney", "Slice",
        "Acko", "Zerodha", "Juspay", "Jupiter", "Jar", "Navi", "CoinDCX",
        "Khatabook",
    ],
    "Indian Consumer & SaaS": [
        "Flipkart", "Myntra", "Swiggy", "Eternal", "Zepto", "Meesho", "Groww",
        "Freshworks", "Zoho", "Postman", "BrowserStack", "Chargebee", "Whatfix",
        "Hasura", "Darwinbox", "Icertis", "UrbanCompany", "Ola", "Delhivery",
        "Licious", "Dream11", "OYO", "NoBroker", "MakeMyTrip", "Practo",
    ],
    "Cloud, Data & Semiconductors": [
        "Nvidia", "AMD", "Intel", "Qualcomm", "Micron", "Databricks",
        "Snowflake", "MongoDB", "Rubrik", "Nutanix", "Sprinklr", "Harness",
        "Twilio", "HighRadius", "Zenoti", "Glance", "InMobi", "Workday",
    ],
    "Enterprise IT & Consulting": [
        "TCS", "Infosys", "Wipro", "Accenture", "Cognizant", "Capgemini",
        "Deloitte", "HCLTech", "LTIMindtree", "Tech Mahindra",
    ],
}

for name, config in COMPANIES.items():
    if config.get('domain'):
        COMPANY_DOMAINS.setdefault(config['domain'], []).append(name)

_COMPANY_TO_DOMAIN: Dict[str, str] = {
    company.strip().lower(): domain
    for domain, companies in COMPANY_DOMAINS.items()
    for company in companies
}


def get_company_domain(company: str) -> str:
    """Returns the configured domain category for a company (or 'Other')."""
    key = str(company or "").strip().lower()
    return _COMPANY_TO_DOMAIN.get(key, "Other")


def parse_csv_env(value: Optional[str]) -> List[str]:
    """Parses a comma-separated environment variable into normalized lowercase tokens."""
    if not value:
        return []
    return [item.strip().lower() for item in value.split(",") if item.strip()]


def filter_jobs_by_domain_and_company(
    jobs: Iterable[Dict[str, Any]],
    allowed_domains: Optional[List[str]] = None,
    allowed_companies: Optional[List[str]] = None,
    excluded_companies: Optional[List[str]] = None,
) -> List[Dict[str, Any]]:
    """
    Applies primary domain filtering and secondary company-specific filtering
    to a collection of job documents.
    """
    dom_set = {d.strip().lower() for d in (allowed_domains or []) if d.strip()}
    comp_set = {c.strip().lower() for c in (allowed_companies or []) if c.strip()}
    excl_set = {c.strip().lower() for c in (excluded_companies or []) if c.strip()}

    filtered: List[Dict[str, Any]] = []
    for job in jobs:
        company = str(job.get("company") or "").strip()
        company_l = company.lower()
        domain = str(job.get("domain") or get_company_domain(company)).strip()
        domain_l = domain.lower()

        if dom_set and domain_l not in dom_set:
            continue
        if comp_set and company_l not in comp_set:
            continue
        if excl_set and company_l in excl_set:
            continue

        filtered.append(job)

    return filtered

"""
Master Job Scraping Runner for India Early-Career Tech Roles.
Executes ATS adapters (Greenhouse, Lever, Workday) and custom company scrapers
through the centralized pipeline and filtering engine.
"""

import uuid
import requests
from urllib.parse import quote_plus
from typing import List, Optional
from db import ensure_indexes, jobs_collection
from pipeline import process_single_job, process_jobs_batch, PipelineMetrics
from filters import DEFAULT_SEARCH_QUERIES
from coordinator import create_run_record, finalize_run_record
from outbox import enqueue_digest_event, process_outbox_batch
from companies import COMPANIES
from adapters.greenhouse import scrape_greenhouse_board
from adapters.lever import scrape_lever_board
from adapters.kula import scrape_kula_board
from adapters.linkedin_guest import scrape_linkedin_guest_company
from adapters.successfactors import scrape_successfactors_site
from scrapers.workday.index import run_workday_scrapers
from scrapers.workday.registry import load_active_workday_companies

# Import custom scrapers
from scrapers.flipkart import scrape_flipkart
from scrapers.swiggy import scrape_swiggy
from scrapers.phonepe import scrape_phonepe
from scrapers.zepto import scrape_zepto
from scrapers.myntra import scrape_myntra
from scrapers.juspay import scrape_juspay
from scrapers.eternal import scrape_eternal
from scrapers.meta import scrape_meta
from scrapers.amd import scrape_amd
from scrapers.qualcomm import scrape_qualcomm
from scrapers.oracle import scrape_oracle
from scrapers.cisco import scrape_cisco
from scrapers.atlassian import scrape_atlassian
from scrapers.uber import scrape_uber
from scrapers.linkedin import scrape_linkedin
from scrapers.servicenow import scrape_servicenow
from scrapers.intuit import scrape_intuit
from scrapers.netflix import scrape_netflix
from scrapers.snowflake import scrape_snowflake
from scrapers.sap import scrape_sap
from scrapers.micron import scrape_micron
from scrapers.paypal import scrape_paypal
from scrapers.zoom import scrape_zoom
from scrapers.zerodha import scrape_zerodha
from scrapers.zoho import scrape_zoho
from scrapers.adobe import scrape_adobe
from scrapers.apple import scrape_apple
from scrapers.google import scrape_google
from scrapers.microsoft import scrape_microsoft
from scrapers.chargebee import scrape_chargebee
from scrapers.jupiter import scrape_jupiter
from scrapers.jar import scrape_jar
from scrapers.navi import scrape_navi
from scrapers.coindcx import scrape_coindcx
from scrapers.khatabook import scrape_khatabook
from scrapers.whatfix import scrape_whatfix
from scrapers.freshworks import scrape_freshworks
from scrapers.hasura import scrape_hasura
from scrapers.icertis import scrape_icertis
from scrapers.darwinbox import scrape_darwinbox
from scrapers.urbancompany import scrape_urbancompany
from scrapers.ola import scrape_ola
from scrapers.delhivery import scrape_delhivery
from scrapers.licious import scrape_licious
from scrapers.dream11 import scrape_dream11
from scrapers.jpmorgan import scrape_jpmorgan
from scrapers.goldman_sachs import scrape_goldman_sachs
from scrapers.bloomberg import scrape_bloomberg
from scrapers.nutanix import scrape_nutanix
from scrapers.deloitte import scrape_deloitte
from scrapers.cognizant import scrape_cognizant
from scrapers.tcs import scrape_tcs
from scrapers.infosys import scrape_infosys
from scrapers.accenture import scrape_accenture
from scrapers.capgemini import scrape_capgemini
from scrapers.ltimindtree import scrape_ltimindtree
from scrapers.tech_mahindra import scrape_tech_mahindra


def scrape_amazon(metrics: Optional[PipelineMetrics] = None):
    """Scrapes Amazon Jobs API for India Software Engineering and related roles."""
    if metrics is None:
        metrics = PipelineMetrics("Amazon")

    queries = DEFAULT_SEARCH_QUERIES

    for q in queries:
        url = (
            "https://www.amazon.jobs/en/search.json?"
            f"base_query={quote_plus(q)}&loc_query=India&country=IND&result_limit=100&offset=0"
        )

        try:
            res = requests.get(url, timeout=20)
            res.raise_for_status()
            data = res.json()

            raw_jobs = []
            for job in data.get("jobs", []):
                job_path = job.get("job_path", "")
                if job_path and not job_path.startswith("/"):
                    job_path = "/" + job_path
                link = "https://www.amazon.jobs" + job_path if job_path else ""

                title = job.get("title", "")
                normalized_location = str(job.get("normalized_location") or job.get("location") or "India")

                raw_jobs.append({
                    "job_id": link or f"amazon-{job.get('id_icims')}",
                    "company": "Amazon",
                    "title": title,
                    "location": normalized_location,
                    "country": "India",
                    "experience_text": "",
                    "apply_link": link,
                    "posted_date": job.get("posted_date", ""),
                    "description": job.get("description_short", ""),
                    "source": "Amazon API",
                })

            process_jobs_batch(raw_jobs, metrics)

        except Exception as e:
            print(f"Amazon fetch query '{q}' failed: {e}")

    metrics.finish(status="SUCCESS")
    return metrics


def run_all_scrapers(
    run_id: Optional[str] = None,
    trigger: str = "CLI",
    manage_run_record: bool = True,
) -> List[PipelineMetrics]:
    """Runs all configured ATS adapters and custom company scrapers with failure isolation."""
    ensure_indexes()
    active_run_id = run_id or f"full-{uuid.uuid4().hex[:12]}"
    if manage_run_record:
        create_run_record(active_run_id, run_type="FULL", trigger=trigger)
    metrics_list: List[PipelineMetrics] = []

    print("\n" + "=" * 70)
    print("STARTING COMPREHENSIVE SDE/INTERN JOB SCRAPING (INDIA)")
    print("=" * 70 + "\n")

    # 1. Custom Company Scrapers
    custom_scrapers = [
        ("Flipkart", scrape_flipkart),
        ("Swiggy", scrape_swiggy),
        ("PhonePe", scrape_phonepe),
        ("Zepto", scrape_zepto),
        ("Myntra", scrape_myntra),
        ("Juspay", scrape_juspay),
        ("Eternal", scrape_eternal),
        ("Amazon", scrape_amazon),
        ("Meta", scrape_meta),
        ("AMD", scrape_amd),
        ("Qualcomm", scrape_qualcomm),
        ("Oracle", scrape_oracle),
        ("Cisco", scrape_cisco),
        ("Atlassian", scrape_atlassian),
        ("Uber", scrape_uber),
        ("LinkedIn", scrape_linkedin),
        ("ServiceNow", scrape_servicenow),
        ("Intuit", scrape_intuit),
        ("Netflix", scrape_netflix),
        ("Snowflake", scrape_snowflake),
        ("SAP", scrape_sap),
        ("Micron", scrape_micron),
        ("PayPal", scrape_paypal),
        ("Zoom", scrape_zoom),
        ("Zerodha", scrape_zerodha),
        ("Zoho", scrape_zoho),
        ("Adobe", scrape_adobe),
        ("Apple", scrape_apple),
        ("Google", scrape_google),
        ("Microsoft", scrape_microsoft),
        ("Chargebee", scrape_chargebee),
        ("Jupiter", scrape_jupiter),
        ("Jar", scrape_jar),
        ("Navi", scrape_navi),
        ("CoinDCX", scrape_coindcx),
        ("Khatabook", scrape_khatabook),
        ("Whatfix", scrape_whatfix),
        ("Freshworks", scrape_freshworks),
        ("Hasura", scrape_hasura),
        ("Icertis", scrape_icertis),
        ("Darwinbox", scrape_darwinbox),
        ("UrbanCompany", scrape_urbancompany),
        ("Ola", scrape_ola),
        ("Delhivery", scrape_delhivery),
        ("Licious", scrape_licious),
        ("Dream11", scrape_dream11),
        ("JPMorgan", scrape_jpmorgan),
        ("Goldman Sachs", scrape_goldman_sachs),
        ("Bloomberg", scrape_bloomberg),
        ("Nutanix", scrape_nutanix),
        ("Deloitte", scrape_deloitte),
        ("Cognizant", scrape_cognizant),
        ("TCS", scrape_tcs),
        ("Infosys", scrape_infosys),
        ("Accenture", scrape_accenture),
        ("Capgemini", scrape_capgemini),
        ("LTIMindtree", scrape_ltimindtree),
        ("Tech Mahindra", scrape_tech_mahindra),
    ]

    for name, scraper_fn in custom_scrapers:
        m = PipelineMetrics(name, defer_notifications=True)
        try:
            scraper_fn(m)
        except Exception as e:
            m.finish(status="ERROR", error_message=str(e))
            print(f"Scraper {name} encountered fatal error: {e}")
        metrics_list.append(m)
        print(m.summary_line())

    # 2. ATS Configured Companies (Greenhouse, Lever, Kula, SuccessFactors, LinkedIn Guest)
    # Workday portals are executed via the Universal Workday Registry below.
    for company, config in COMPANIES.items():
        provider = config.get("provider")
        if provider == "workday":
            continue
        m = PipelineMetrics(f"{company} ({provider.capitalize()})", defer_notifications=True)

        try:
            if provider == "greenhouse":
                scrape_greenhouse_board(
                    company, config["board"], m,
                    india_only=config.get("india_only", False)
                )
            elif provider == "lever":
                scrape_lever_board(company, config["board"], m)
            elif provider == "kula":
                scrape_kula_board(company, config["board"], m)
            elif provider == "successfactors":
                scrape_successfactors_site(
                    company=company,
                    host=config["host"],
                    location=config.get("location", "India"),
                    facet_filters=config.get("facet_filters"),
                    search_queries=config.get("search_queries"),
                    metrics=m,
                )
            elif provider == "linkedin_guest":
                scrape_linkedin_guest_company(
                    company=company,
                    match_tokens=config.get("match_tokens"),
                    search_terms=config.get("search_terms"),
                    metrics=m
                )
        except Exception as e:
            m.finish(status="ERROR", error_message=str(e))
            print(f"ATS {company} encountered fatal error: {e}")

        metrics_list.append(m)
        print(m.summary_line())

    # 3. Universal Workday Registry Scrapers
    workday_companies = load_active_workday_companies()
    workday_metrics = run_workday_scrapers(workday_companies)
    for wm in workday_metrics:
        metrics_list.append(wm)
        print(wm.summary_line())

    # Execution Report Summary Table
    print("\n" + "=" * 75)
    print(f"{'Company / Source':<25} {'Status':<8} {'Fetched':>8} {'Qualified':>11} {'New':>6} {'Duration':>10}")
    print("-" * 75)
    total_fetched = sum(m.fetched for m in metrics_list)
    total_qualified = sum(m.qualified for m in metrics_list)
    total_new = sum(m.new_jobs for m in metrics_list)

    for m in metrics_list:
        status_str = "OK" if m.status == "SUCCESS" else "FAIL"
        print(f"{m.scraper_name:<25} {status_str:<8} {m.fetched:>8} {m.qualified:>11} {m.new_jobs:>6} {m.duration_seconds:>9}s")

    print("-" * 75)
    print(f"{'TOTAL':<25} {'':<8} {total_fetched:>8} {total_qualified:>11} {total_new:>6}")
    print("=" * 75 + "\n")
    print(f"Total jobs stored in MongoDB: {jobs_collection.count_documents({})}")

    all_new_jobs = [job for m in metrics_list for job in m.new_job_docs]
    try:
        enqueue_digest_event(active_run_id, all_new_jobs)
        process_outbox_batch(max_events=10, worker_id=active_run_id)
    except Exception as outbox_err:
        print(f"Warning: notification outbox processing failed: {outbox_err}")

    if manage_run_record:
        finalize_run_record(active_run_id, metrics_list)

    return metrics_list


if __name__ == "__main__":
    run_all_scrapers()
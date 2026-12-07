from scrapers.workday.processors.experience_classifier import classify_experience
from scrapers.workday.processors.job_normalizer import normalize_workday_job
from scrapers.workday.processors.location_normalizer import normalize_location
from scrapers.workday.processors.title_matcher import (
    CORE_SWE_CATEGORIES,
    classify_job_title,
    get_role_tier,
)


def test_title_matcher_word_boundaries_and_categories():
    assert "software" in classify_job_title("Software Engineer II")
    assert "software" in classify_job_title("SDE I - Backend")
    assert "devops_sre" in classify_job_title("Site Reliability Engineer (SRE)")
    assert "security" in classify_job_title("Application Security Engineer")
    assert "embedded" in classify_job_title("Embedded Software Engineer")

    # Word-boundary guard: 'sweet' or 'answer' must not match SWE
    assert classify_job_title("Customer Answer Specialist") == []
    assert classify_job_title("Sweetener Sales Manager") == []
    assert classify_job_title("Software Engineering Manager") == []

    # Configurable category filtering and two-level role_tier
    assert classify_job_title("Data Engineer", enabled_categories=CORE_SWE_CATEGORIES) == []
    data_cats = classify_job_title("Data Engineer")
    assert "data" in data_cats
    assert get_role_tier(data_cats) == "EXTENDED_ENGINEERING"
    assert get_role_tier(classify_job_title("Backend Engineer")) == "CORE_SWE"


def test_experience_classifier_range_and_title_precedence():
    res_range = classify_experience("Backend Engineer", "Requires 5-8 years of experience in Go.")
    assert res_range["min_exp"] == 5.0
    assert res_range["max_exp"] == 8.0
    assert res_range["experience_level"] == "SENIOR"
    assert res_range["experience_source"] == "DESCRIPTION_RANGE"
    assert res_range["experience_confidence"] == "MEDIUM"
    assert "5-8" in res_range["experience_text"]

    res_intern = classify_experience("Software Engineer Intern", "2+ years preferred")
    assert res_intern["experience_level"] == "INTERNSHIP"
    assert res_intern["experience_source"] == "TITLE"
    assert res_intern["experience_confidence"] == "HIGH"

    res_senior = classify_experience("Senior Software Engineer", "")
    assert res_senior["experience_level"] == "SENIOR"
    assert res_senior["experience_source"] == "TITLE"


def test_location_normalizer_global_and_multi_location():
    assert normalize_location("Bangalore, India")["country"] == "India"
    assert normalize_location("Seattle, WA, USA")["country"] == "United States"
    assert normalize_location("Paris, France")["country"] == "France"
    assert normalize_location("Tokyo, Japan")["country"] == "Japan"
    assert normalize_location("Dublin, Ireland")["country"] == "Ireland"

    multi = normalize_location("Bangalore, India; Seattle, WA, USA")
    assert multi["countries"] == ["India", "United States"]
    assert multi["country"] == "India"

    unknown = normalize_location("Austin")
    assert unknown["country"] is None
    assert unknown["countries"] == []


def test_job_normalizer_tenant_scoped_id_and_missing_description():
    company_cfg = {
        "company": "Nvidia",
        "origin": "https://nvidia.wd5.myworkdayjobs.com",
        "tenant": "nvidia",
        "site": "NVIDIAExternalCareerSite",
    }
    listing = {
        "title": "Software Engineer",
        "externalPath": "/job/India/Software-Engineer_JR123456",
        "locationsText": "Bangalore, India",
        "postedOn": "Posted 2 Days Ago",
        "bulletFields": ["JR123456"],
    }
    job = normalize_workday_job(company_cfg, listing, details=None, run_id="run-1")
    assert job is not None
    assert job["job_id"] == "workday:nvidia:/job/India/Software-Engineer_JR123456"
    assert job["description"] is None
    assert job["country"] == "India"
    assert job["last_seen_run_id"] == "run-1"
    assert job["ats_tenant"] == "nvidia"
    assert job["ats_career_site"] == "NVIDIAExternalCareerSite"
    assert job["role_tier"] == "CORE_SWE"


def test_unknown_experience_defaults_to_unknown_not_mid():
    res = classify_experience("Software Engineer", "Build scalable services.")
    assert res["experience_level"] == "UNKNOWN"
    assert res["experience_source"] == "DEFAULT"
    assert res["experience_confidence"] == "LOW"


def test_job_id_uses_verified_detail_req_id_over_unverified_bullet_fields():
    company_cfg = {
        "company": "Nvidia",
        "origin": "https://nvidia.wd5.myworkdayjobs.com",
        "tenant": "nvidia",
        "site": "NVIDIAExternalCareerSite",
    }
    listing = {
        "title": "Embedded Software Engineer",
        "externalPath": "/job/India/Embedded_123",
        "bulletFields": ["Posted Today"],  # Not a req ID
    }
    # Without details, should use externalPath, NOT bulletFields[0]
    job_no_detail = normalize_workday_job(company_cfg, listing, details=None)
    assert job_no_detail is not None
    assert job_no_detail["job_id"] == "workday:nvidia:/job/India/Embedded_123"
    assert job_no_detail["prevalidated_track"] == "Embedded & Firmware Engineering"

    # With verified jobReqId in details, uses jobReqId
    job_with_detail = normalize_workday_job(company_cfg, listing, details={"jobReqId": "JR999"})
    assert job_with_detail is not None
    assert job_with_detail["job_id"] == "workday:nvidia:JR999"

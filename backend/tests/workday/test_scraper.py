import sys
from unittest.mock import MagicMock, patch

# Stub db before importing pipeline/workday modules
if "db" not in sys.modules:
    sys.modules["db"] = MagicMock()

from filters import evaluate_job
from scrapers.workday.client import WorkdayBlockedError, WorkdayTransientError
from scrapers.workday.scraper import expire_stale_jobs, fetch_all_jobs, scrape_company


def _company():
    return {
        "company": "Nvidia",
        "career_url": "https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite",
        "origin": "https://nvidia.wd5.myworkdayjobs.com",
        "host": "nvidia.wd5.myworkdayjobs.com",
        "tenant": "nvidia",
        "site": "NVIDIAExternalCareerSite",
    }


def test_fetch_all_jobs_pagination_completeness(monkeypatch):
    monkeypatch.setattr("scrapers.workday.scraper.PAGE_SIZE", 2)
    monkeypatch.setattr("scrapers.workday.scraper.MAX_JOBS_PER_COMPANY", 4)

    client = MagicMock()
    client.search_jobs.side_effect = [
        {"total": 3, "jobPostings": [{"title": "SWE 1", "externalPath": "/p1"}, {"title": "SWE 2", "externalPath": "/p2"}]},
        {"total": 3, "jobPostings": [{"title": "SWE 3", "externalPath": "/p3"}]},
    ]
    postings, meta = fetch_all_jobs(_company(), client=client, sleep_fn=lambda _: None)
    assert len(postings) == 3
    assert meta["complete_run"] is True
    assert meta["max_limit_reached"] is False


def test_fetch_all_jobs_hits_max_limit(monkeypatch):
    monkeypatch.setattr("scrapers.workday.scraper.PAGE_SIZE", 2)
    monkeypatch.setattr("scrapers.workday.scraper.MAX_JOBS_PER_COMPANY", 2)

    client = MagicMock()
    client.search_jobs.return_value = {
        "total": 5000,
        "jobPostings": [{"title": "SWE 1", "externalPath": "/p1"}, {"title": "SWE 2", "externalPath": "/p2"}],
    }
    postings, meta = fetch_all_jobs(_company(), client=client, sleep_fn=lambda _: None)
    assert len(postings) == 2
    assert meta["max_limit_reached"] is True
    assert meta["complete_run"] is False


@patch("scrapers.workday.scraper.process_single_job")
def test_per_job_detail_transient_error_does_not_abort_company(mock_process):
    client = MagicMock()
    client.check_access_policy.return_value = True
    client.search_jobs.return_value = {
        "total": 2,
        "jobPostings": [
            {"title": "Software Engineer", "externalPath": "/job/1", "locationsText": "Bangalore, India"},
            {"title": "Backend Engineer", "externalPath": "/job/2", "locationsText": "Hyderabad, India"},
        ],
    }
    client.get_job_details.side_effect = [
        WorkdayTransientError("HTTP 500"),
        {"jobPostingInfo": {"jobReqId": "JR2", "title": "Backend Engineer", "location": "Hyderabad, India"}},
    ]

    metrics = scrape_company(_company(), client=client, sleep_fn=lambda _: None)
    assert metrics.status == "SUCCESS"
    assert mock_process.call_count == 2


@patch("scrapers.workday.scraper.workday_companies_collection")
def test_403_marks_company_blocked_and_stops(mock_wd_col):
    client = MagicMock()
    client.check_access_policy.return_value = True
    client.search_jobs.side_effect = WorkdayBlockedError("HTTP 403", status_code=403)

    metrics = scrape_company(_company(), client=client, sleep_fn=lambda _: None)
    assert metrics.status == "ERROR"
    mock_wd_col.update_one.assert_called()
    update_payload = mock_wd_col.update_one.call_args[0][1]["$set"]
    assert update_payload["status"] == "BLOCKED"


@patch("scrapers.workday.scraper.jobs_collection")
def test_incomplete_run_never_expires_jobs(mock_jobs_col):
    expired = expire_stale_jobs(
        "Nvidia",
        "run-1",
        {"total_reported": 5000, "jobs_fetched": 2000, "max_limit_reached": True, "complete_run": False},
    )
    assert expired == 0
    mock_jobs_col.find.assert_not_called()


def test_filters_preserve_india_default_and_allow_workday_global():
    # Default remains India-only
    res_default = evaluate_job("Software Engineer", location="Seattle, WA, USA")
    assert res_default["valid"] is False
    assert res_default["reason"] == "non_india"

    # GLOBAL allows countries outside the original 7 (e.g. France, Japan)
    assert evaluate_job("Software Engineer", location="Paris, France", geography_mode="GLOBAL")["valid"] is True
    assert evaluate_job("Software Engineer", location="Tokyo, Japan", geography_mode="GLOBAL")["valid"] is True

    # Unknown location excluded under GLOBAL, retained under GLOBAL_WITH_UNKNOWN
    assert evaluate_job("Software Engineer", location="Remote", geography_mode="GLOBAL")["valid"] is False
    assert evaluate_job("Software Engineer", location="Remote", geography_mode="GLOBAL_WITH_UNKNOWN")["valid"] is True


def test_2000_cap_reported_total_blocks_expiration(monkeypatch):
    monkeypatch.setattr("scrapers.workday.scraper.PAGE_SIZE", 2)
    monkeypatch.setattr("scrapers.workday.scraper.MAX_JOBS_PER_COMPANY", 2)

    client = MagicMock()
    client.search_jobs.return_value = {
        "total": 2,  # Capped reported total equal to MAX_JOBS_PER_COMPANY
        "jobPostings": [{"title": "SWE 1", "externalPath": "/p1"}, {"title": "SWE 2", "externalPath": "/p2"}],
    }
    postings, meta = fetch_all_jobs(_company(), client=client, sleep_fn=lambda _: None)
    assert len(postings) == 2
    assert meta["max_limit_reached"] is True
    assert meta["expiration_eligible"] is False


@patch("scrapers.workday.scraper.process_single_job")
def test_facet_partitioning_deduplicates_across_facets(mock_process):
    company = {
        **_company(),
        "facet_partitions": [{"locationCountry": ["in"]}, {"locationCountry": ["us"]}],
    }
    client = MagicMock()
    client.check_access_policy.return_value = True
    client.search_jobs.side_effect = [
        {"total": 1, "jobPostings": [{"title": "Software Engineer", "externalPath": "/job/shared"}]},
        {"total": 1, "jobPostings": [{"title": "Software Engineer", "externalPath": "/job/shared"}]},
    ]
    client.get_job_details.return_value = {"jobPostingInfo": {"jobReqId": "JR1", "title": "Software Engineer"}}

    metrics = scrape_company(company, client=client, sleep_fn=lambda _: None)
    assert metrics.status == "SUCCESS"
    assert mock_process.call_count == 1


@patch("scrapers.workday.scraper.jobs_collection")
def test_4_run_expiration_grace_sequence(mock_jobs_col):
    """
    Run 1: Complete - job found (missed_complete_runs = 0)
    Run 2: Complete - job missing (missed_complete_runs -> 1, still ACTIVE)
    Run 3: Incomplete - job missing (skipped, missed_complete_runs stays 1)
    Run 4: Complete - job missing (missed_complete_runs -> 2 -> EXPIRED)
    """
    job_doc = {"_id": "id1", "missed_complete_runs": 0}
    mock_jobs_col.find.return_value = [job_doc]

    # Run 2 (complete, missing -> misses=1)
    expired_2 = expire_stale_jobs("Nvidia", "run-2", {"expiration_eligible": True}, grace_runs=2)
    assert expired_2 == 0
    assert mock_jobs_col.update_one.call_args[0][1]["$set"]["missed_complete_runs"] == 1
    assert "status" not in mock_jobs_col.update_one.call_args[0][1]["$set"]

    # Run 3 (incomplete, missing -> must NOT increment misses or expire)
    job_doc["missed_complete_runs"] = 1
    mock_jobs_col.find.reset_mock()
    mock_jobs_col.update_one.reset_mock()
    expired_3 = expire_stale_jobs("Nvidia", "run-3", {"expiration_eligible": False}, grace_runs=2)
    assert expired_3 == 0
    mock_jobs_col.find.assert_not_called()

    # Run 4 (complete, missing -> misses=2 -> EXPIRED)
    expired_4 = expire_stale_jobs("Nvidia", "run-4", {"expiration_eligible": True}, grace_runs=2)
    assert expired_4 == 1
    assert mock_jobs_col.update_one.call_args[0][1]["$set"]["status"] == "EXPIRED"
    assert mock_jobs_col.update_one.call_args[0][1]["$set"]["missed_complete_runs"] == 2


@patch("pipeline.jobs_collection")
@patch("pipeline.send_telegram_notification")
def test_telegram_not_sent_on_existing_job_update(mock_notify, mock_jobs_col):
    from pipeline import PipelineMetrics, process_single_job

    mock_jobs_col.update_one.return_value = MagicMock(upserted_id=None)
    metrics = PipelineMetrics("Nvidia (Workday)")
    saved = process_single_job(
        {
            "job_id": "workday:nvidia:JR1",
            "company": "Nvidia",
            "title": "Software Engineer",
            "location": "Bangalore, India",
            "apply_link": "https://nvidia.wd5.myworkdayjobs.com/NVIDIAExternalCareerSite/job/1",
        },
        metrics=metrics,
    )
    assert saved is not None
    assert metrics.new_jobs == 0
    mock_notify.assert_not_called()


@patch("scrapers.workday.scraper.expire_stale_jobs")
@patch("scrapers.workday.scraper.process_single_job")
def test_non_exhaustive_facets_or_keywords_block_expiration(mock_process, mock_expire):
    company = {
        **_company(),
        "search_queries": ["software engineer"],  # Keyword subset, not full board
    }
    client = MagicMock()
    client.check_access_policy.return_value = True
    client.search_jobs.return_value = {
        "total": 1,
        "jobPostings": [{"title": "Software Engineer", "externalPath": "/job/1"}],
    }
    client.get_job_details.return_value = {"jobPostingInfo": {"jobReqId": "JR1", "title": "Software Engineer"}}

    metrics = scrape_company(company, client=client, sleep_fn=lambda _: None)
    assert metrics.status == "SUCCESS"
    meta = mock_expire.call_args[0][2]
    assert meta["expiration_eligible"] is False


def test_india_country_facets_not_applied_in_global_mode():
    company = {
        **_company(),
        "country_facets": ["india-facet-id"],
    }
    client = MagicMock()
    client.check_access_policy.return_value = True
    client.search_jobs.return_value = {"total": 0, "jobPostings": []}

    scrape_company(company, geography_mode="GLOBAL_WITH_UNKNOWN", client=client, sleep_fn=lambda _: None)
    assert client.search_jobs.call_args.kwargs["applied_facets"] == {}

    client.search_jobs.reset_mock()
    scrape_company(company, geography_mode="INDIA", client=client, sleep_fn=lambda _: None)
    assert client.search_jobs.call_args.kwargs["applied_facets"] == {"locationCountry": ["india-facet-id"]}


@patch("scrapers.workday.scraper.process_single_job")
def test_robots_disallowed_detail_endpoint_is_never_requested(mock_process):
    client = MagicMock()
    client.check_access_policy.side_effect = [True, False]  # Listing allowed, detail disallowed
    client.search_jobs.return_value = {
        "total": 1,
        "jobPostings": [{"title": "Software Engineer", "externalPath": "/job/secret"}],
    }

    metrics = scrape_company(_company(), client=client, sleep_fn=lambda _: None)
    assert metrics.status == "SUCCESS"
    client.get_job_details.assert_not_called()
    assert mock_process.call_count == 1


@patch("pipeline.jobs_collection")
def test_embedded_and_security_roles_survive_central_pipeline(mock_jobs_col):
    from pipeline import PipelineMetrics, process_single_job
    from scrapers.workday.processors.job_normalizer import normalize_workday_job

    mock_jobs_col.update_one.return_value = MagicMock(upserted_id="id1")
    for title in ("Embedded Software Engineer", "Application Security Engineer"):
        raw = normalize_workday_job(
            _company(),
            {"title": title, "externalPath": f"/job/{title.replace(' ', '_')}"},
            details={"jobReqId": "JR10", "title": title, "location": "Berlin, Germany"},
        )
        assert raw is not None
        saved = process_single_job(raw, metrics=PipelineMetrics("Nvidia"), geography_mode="GLOBAL")
        assert saved is not None, f"{title} should survive central pipeline"

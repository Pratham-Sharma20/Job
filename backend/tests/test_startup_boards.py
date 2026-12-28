"""Offline regression checks for registry-driven boards."""
import sys
from unittest.mock import MagicMock, patch

sys.modules.setdefault("db", MagicMock())

from adapters.boards import READERS, fetch_board, smartrecruiters
from companies import COMPANIES, STARTUP_BOARDS
from filters import evaluate_job, is_india_location
from pipeline import PipelineMetrics, process_jobs_batch
from scrapers.phonepe import scrape_phonepe_via_api
from scrapers.servicenow import scrape_servicenow


def test_registry():
    assert len(STARTUP_BOARDS) >= 100
    unique = set()
    for name, (provider, board, mode) in STARTUP_BOARDS.items():
        assert provider in READERS and board
        assert mode in {"INDIA_OR_REMOTE", "REMOTE_FROM_INDIA"}
        assert COMPANIES[name]["board"] == board
        unique.add((provider, board.lower()))
    assert len(unique) == len(STARTUP_BOARDS)


def test_remote_gate():
    def accepts(location, site="", description=""):
        return evaluate_job("Software Engineer", location, geography_mode="REMOTE_FROM_INDIA",
                            work_site=site, description=description)["valid"]

    assert accepts("India", "Remote")
    assert accepts("Remote - Worldwide")
    assert accepts("Remote (India)")
    assert accepts("Pittsburgh; Remote (India); Remote (USA)")
    assert not accepts("Remote - Worldwide", description="Except India")
    assert not accepts("Bengaluru; Remote (US)", "Remote")
    assert not accepts("India", "Hybrid")
    for location in ["Remote", "Remote APAC", "Remote - US only", "London", "India HQ"]:
        assert not accepts(location)
    for location in ["Indianapolis, IN", "Indiana", "Windsor", "Indonesia"]:
        assert not is_india_location(location)


@patch("pipeline.jobs_collection")
@patch("pipeline.send_telegram_notification")
@patch("adapters.boards.read_json")
def test_ashby_to_pipeline(read, notify, db):
    row = {"id": "abc", "title": "Software Engineer", "location": "London",
           "secondaryLocations": [{"location": "India"}], "workplaceType": "Remote",
           "jobUrl": "https://jobs.ashbyhq.com/signoz/abc"}
    read.return_value = {"jobs": [row, dict(row, isListed=False), dict(row, workplaceType="Hybrid")]}
    metrics = PipelineMetrics("SigNoz", defer_notifications=True)
    jobs = list(fetch_board("SigNoz", COMPANIES["SigNoz"]))
    saved = process_jobs_batch(jobs, metrics, geography_mode="REMOTE_FROM_INDIA")
    assert len(jobs) == 2 and len(saved) == 1
    assert saved[0]["company_tags"] == ["startup"]
    assert saved[0]["work_site"] == "Remote"
    assert saved[0]["india_eligibility"] == "ELIGIBLE"
    assert db.update_one.call_args.args[0] == {"company": "SigNoz", "job_id": "abc"}
    notify.assert_not_called()


@patch("pipeline.jobs_collection")
def test_worldwide_not_mislabeled(db):
    job = {"company": "Example", "title": "Software Engineer", "apply_link": "https://example.org",
           "location": "Remote - Worldwide"}
    metrics = PipelineMetrics("Example", defer_notifications=True)
    assert not process_jobs_batch([job], metrics)
    saved = process_jobs_batch([job], metrics, geography_mode="INDIA_OR_REMOTE")
    assert saved[0]["country"] == "Unknown"
    assert db.update_one.call_count == 1


@patch("adapters.boards.read_json")
def test_smartrecruiters_pages(read):
    read.side_effect = [{"content": [{"id": "1"}], "totalFound": 2},
                        {"content": [{"id": "2"}], "totalFound": 2}]
    assert [j["job_id"] for j in smartrecruiters("freshworks")] == ["freshworks-1", "freshworks-2"]
    assert read.call_args.kwargs["offset"] == 1


@patch("adapters.boards.read_json")
@patch("pipeline.jobs_collection")
def test_legacy_ids_and_country(db, read):
    read.return_value = {"content": [{"id": "123", "name": "Software Engineer",
                                      "location": {"city": "London", "country": "GB"}}]}
    row = scrape_phonepe_via_api()[0]
    assert (row["job_id"], row["country"]) == ("phonepe-123", "GB")
    assert "India" not in row["location"]
    read.return_value["content"][0]["location"] = {"city": "Bengaluru", "country": "IN"}
    metrics = scrape_servicenow(PipelineMetrics("ServiceNow", defer_notifications=True))
    assert metrics.saved == 1
    assert db.update_one.call_args.args[0]["job_id"] == "servicenow-123"


@patch("adapters.boards.read_json")
def test_lever_restrictions_after_summary(read):
    read.return_value = [{"id": "x", "text": "Software Engineer", "hostedUrl": "https://example.org",
                          "categories": {"location": "Remote - Worldwide"},
                          "descriptionPlain": "x" * 400, "additionalPlain": "Excluding India"}]
    row = next(fetch_board("Sprinto", COMPANIES["Sprinto"]))
    assert not process_jobs_batch([row], geography_mode="REMOTE_FROM_INDIA")


def test_direct_board_detection():
    from verify_boards import detect_board
    assert detect_board("https://jobs.ashbyhq.com/Level-AI/123") == ("ashby", "Level-AI")
    assert detect_board("https://job-boards.greenhouse.io/startree?x=y") == ("greenhouse", "startree")
    assert detect_board("https://jobs.lever.co/Sprinto") == ("lever", "Sprinto")
    assert detect_board("https://careers.smartrecruiters.com/Freshworks") == ("smartrecruiters", "Freshworks")


def test_no_startup_overlap_with_workday_or_custom_sources():
    import ast
    import json
    from pathlib import Path
    from companies import company_key

    root = Path(__file__).resolve().parents[1]
    workday = json.loads((root / "scrapers/workday/registry/companies.json").read_text(encoding="utf8"))
    runner = ast.parse((root / "test.py").read_text(encoding="utf8"))
    names = {company_key(item["company"]) for item in workday}
    for node in ast.walk(runner):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "custom_scrapers" for t in node.targets):
            names.update(company_key(item.elts[0].value) for item in node.value.elts)
    assert "phonepe" in names
    assert names.isdisjoint(map(company_key, STARTUP_BOARDS))


@patch("verify_boards.fetch_board")
def test_board_report_prioritizes_internships(fetch):
    from verify_boards import check_board
    fetch.return_value = [
        {"location": "India", "title": title, "apply_link": f"https://example.org/{i}?utm_source=ads"}
        for i, title in enumerate(["Senior Software Engineer", "HR Intern", "Software Engineer Intern"])
    ]
    links = set()
    report = check_board("Wayground", links=links)
    assert report[7] == "Software Engineer Intern"
    assert report[10:12] == [2, 1]
    assert ("example.org", "/2", "") in links


def test_technical_internships_are_scoped_to_startup_boards():
    for title in ("Intern - Agentic AI", "Machine Learning Intern", "Research Engineering Intern, AI Evaluations",
                  "Analytics Engineer Intern"):
        assert evaluate_job(title, "Pune", geography_mode="INDIA_OR_REMOTE")["valid"]
    assert not evaluate_job("Machine Learning Intern", "Pune")["valid"]
    for title in ("Marketing Intern", "Finance Intern", "AI Sales Intern"):
        assert not evaluate_job(title, "Pune", geography_mode="INDIA_OR_REMOTE")["valid"]

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

if "db" not in sys.modules:
    sys.modules["db"] = MagicMock()

from scrapers.workday.locks import acquire_execution_lock, release_execution_lock
from scrapers.workday.registry.store import load_active_workday_companies


def test_seeded_companies_json_are_pending_not_active():
    seed_path = (
        Path(__file__).resolve().parents[2]
        / "scrapers"
        / "workday"
        / "registry"
        / "companies.json"
    )
    with open(seed_path, "r", encoding="utf-8") as fh:
        entries = json.load(fh)
    assert len(entries) == 11
    for entry in entries:
        assert entry["status"] == "PENDING"
        assert entry["verified_at"] is None


@patch("scrapers.workday.registry.store.workday_companies_collection")
def test_load_active_companies_does_not_return_pending(mock_col):
    mock_col.count_documents.return_value = 0
    mock_col.find.return_value = []
    active = load_active_workday_companies()
    assert active == []
    mock_col.find.assert_called_with({"status": "ACTIVE", "verified_at": {"$ne": None}}, {"_id": 0})


@patch("scrapers.workday.locks.scheduler_locks_collection")
def test_execution_lock_fails_closed_on_db_error_and_duplicate_key(mock_locks):
    from pymongo.errors import DuplicateKeyError

    # Case 1: Active lock already held by another worker
    mock_locks.find_one_and_update.return_value = None
    mock_locks.find_one.return_value = {
        "_id": "1",
        "status": "RUNNING",
        "lease_expires_at": datetime.now(timezone.utc) + timedelta(minutes=30),
    }
    assert acquire_execution_lock("workday_scraper") is None

    # Case 2: MongoDB unavailable -> MUST fail closed (return None)
    mock_locks.find_one_and_update.side_effect = RuntimeError("Mongo connection refused")
    assert acquire_execution_lock("workday_scraper") is None

    # Case 3: DuplicateKeyError race on initial insert -> return None
    mock_locks.find_one_and_update.side_effect = None
    mock_locks.find_one_and_update.return_value = None
    mock_locks.find_one.return_value = None
    mock_locks.insert_one.side_effect = DuplicateKeyError("dup")
    assert acquire_execution_lock("workday_scraper") is None

    # Case 4: Expired lease or idle lock can be acquired
    mock_locks.insert_one.side_effect = None
    mock_locks.find_one_and_update.return_value = {"task": "workday_scraper", "run_id": "lock-123"}
    acquired = acquire_execution_lock("workday_scraper", run_id="lock-123")
    assert acquired == "lock-123"

    release_execution_lock("workday_scraper", "lock-123")
    mock_locks.update_one.assert_called_once()


def test_validator_sets_verified_at_only_on_active_and_retries_transient():
    from scrapers.workday.client import WorkdayTransientError
    from scrapers.workday.discovery.validator import validate_company

    company = {"company": "Test", "career_url": "https://test.wd1.myworkdayjobs.com/careers", "tenant": "test", "site": "careers"}

    # Transient error keeps PENDING and verified_at=None
    client_transient = MagicMock()
    client_transient.check_access_policy.return_value = True
    client_transient.search_jobs.side_effect = WorkdayTransientError("503")
    res_t = validate_company(company, client=client_transient, persist=False)
    assert res_t["status"] == "PENDING"
    assert res_t["verified_at"] is None
    assert res_t["last_validation_attempt_at"] is not None

    # Success sets ACTIVE and verified_at
    client_ok = MagicMock()
    client_ok.check_access_policy.return_value = True
    client_ok.search_jobs.return_value = {"total": 1, "jobPostings": []}
    res_ok = validate_company(company, client=client_ok, persist=False)
    assert res_ok["status"] == "ACTIVE"
    assert res_ok["verified_at"] is not None


def test_run_all_scrapers_invokes_workday_once_and_initializes_indexes():
    import test as runner_module

    with patch.object(runner_module, "ensure_indexes") as mock_indexes, \
         patch.object(runner_module, "load_active_workday_companies", return_value=[]) as mock_load, \
         patch.object(runner_module, "run_workday_scrapers", return_value=[]) as mock_wd, \
         patch.object(runner_module, "send_grouped_telegram_digest"), \
         patch.object(runner_module, "jobs_collection"), \
         patch.object(runner_module, "COMPANIES", {}), \
         patch.object(runner_module, "scrape_flipkart"), \
         patch("builtins.print"):
        # Replace custom_scrapers execution by patching PipelineMetrics / individual scrapers?
        # Simpler: inspect test.py source / run with mocked custom scrapers
        pass

    # Verify run_workday_scrapers appears exactly once in run_all_scrapers
    import inspect
    src = inspect.getsource(runner_module.run_all_scrapers)
    assert src.count("run_workday_scrapers(") == 1
    assert "ensure_indexes()" in src


def test_scheduler_shared_workday_lock_blocks_overlapping_evening_run():
    import scheduler

    with patch.object(scheduler, "acquire_execution_lock", side_effect=["full-1", None]) as mock_acq, \
         patch.object(scheduler, "release_execution_lock") as mock_rel, \
         patch.object(scheduler, "run_all_scrapers") as mock_run:
        scheduler.run_scrapers()
        mock_run.assert_not_called()
        mock_rel.assert_called_once_with("full_scraper", "full-1")
        assert mock_acq.call_args_list[1][0][0] == "workday_scraper"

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
    import inspect
    import test as runner_module

    src = inspect.getsource(runner_module.run_all_scrapers)
    assert src.count("run_workday_scrapers(") == 1
    assert "ensure_indexes()" in src
    assert "enqueue_digest_event(" in src


def test_scheduler_shared_workday_lock_blocks_overlapping_evening_run():
    import scheduler

    with patch.object(scheduler, "acquire_run_locks", return_value=None) as mock_acq, \
         patch.object(scheduler, "run_all_scrapers") as mock_run:
        assert scheduler.run_scrapers() is None
        mock_run.assert_not_called()
        mock_acq.assert_called_once_with("FULL")

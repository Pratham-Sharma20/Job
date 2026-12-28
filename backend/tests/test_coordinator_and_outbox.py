import sys
from unittest.mock import MagicMock, patch

if "db" not in sys.modules:
    sys.modules["db"] = MagicMock()

import coordinator
import outbox


def test_finalize_run_record_computes_partial_and_succeeded():
    m_ok = MagicMock(status="SUCCESS", fetched=10, qualified=4, new_jobs=2, saved=4, rejection_reasons={"non_india": 6})
    m_fail = MagicMock(status="ERROR", fetched=0, qualified=0, new_jobs=0, saved=0, rejection_reasons={})

    with patch.object(coordinator, "scraper_runs_collection"):
        assert coordinator.finalize_run_record("r1", [m_ok]) == "SUCCEEDED"
        assert coordinator.finalize_run_record("r2", [m_ok, m_fail]) == "PARTIAL"
        assert coordinator.finalize_run_record("r3", [m_fail]) == "FAILED"


def test_acquire_run_locks_releases_full_if_workday_busy():
    with patch.object(coordinator, "acquire_execution_lock", side_effect=["r1", None]), \
         patch.object(coordinator, "release_execution_lock") as mock_rel:
        assert coordinator.acquire_run_locks("FULL") is None
        mock_rel.assert_called_once()
        assert mock_rel.call_args[0][0] == "full_scraper"


@patch("outbox.notification_outbox_collection")
@patch("outbox._post_telegram_message")
def test_outbox_partial_chunk_delivery_does_not_resend_confirmed_chunk(mock_post, mock_col):
    event = {
        "event_id": "digest-1",
        "attempts": 0,
        "max_attempts": 3,
        "payload": {
            "chunks": [
                {"chunk_index": 0, "text": "chunk0", "delivered": False},
                {"chunk_index": 1, "text": "chunk1", "delivered": False},
            ]
        },
    }
    # First attempt: chunk 0 succeeds, chunk 1 fails
    mock_post.side_effect = [True, False]
    with patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "tok", "TELEGRAM_CHAT_ID": "123"}):
        status1 = outbox.process_outbox_event(event)
        assert status1 == "RETRY"
        assert event["payload"]["chunks"][0]["delivered"] is True
        assert event["payload"]["chunks"][1]["delivered"] is False

        # Second attempt: only chunk 1 should be sent
        mock_post.reset_mock()
        mock_post.side_effect = [True]
        event["attempts"] = 1
        status2 = outbox.process_outbox_event(event)
        assert status2 == "DELIVERED"
        assert mock_post.call_count == 1
        assert mock_post.call_args.kwargs["text"] == "chunk1"


@patch("outbox.notification_outbox_collection")
@patch("outbox._post_telegram_message", return_value=False)
def test_outbox_moves_to_dead_after_max_attempts(mock_post, mock_col):
    event = {
        "event_id": "digest-dead",
        "attempts": 2,
        "max_attempts": 3,
        "payload": {"chunks": [{"chunk_index": 0, "text": "msg", "delivered": False}]},
    }
    with patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "tok", "TELEGRAM_CHAT_ID": "123"}):
        assert outbox.process_outbox_event(event) == "DEAD"


def test_source_health_failure_empty_and_recovery():
    from pipeline import PipelineMetrics
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    m = PipelineMetrics("Test")
    m.fetched = 5
    m.finish()
    old = coordinator.source_health(m, {}, "a", now)
    m.fetched = 0
    old = coordinator.source_health(m, old, "b", now)
    assert old["state"] == "ZERO_AFTER_RESULTS"
    m.finish("ERROR")
    for run in ["c", "d"]:
        old = coordinator.source_health(m, old, run, now)
    assert old["consecutive_failures"] == 2
    m.finish()
    m.fetched = 2
    new = coordinator.source_health(m, old, "e", now)
    assert new["state"] == "OK" and not new["consecutive_failures"]


def test_actions_releases_locks_on_failure():
    import scheduler
    ctx = {"run_id": "run", "locks": ["full_scraper", "workday_scraper"]}
    with patch.object(scheduler, "acquire_run_locks", return_value=ctx), patch.object(
        scheduler, "run_all_scrapers", side_effect=RuntimeError("offline")
    ), patch.object(scheduler, "release_run_locks") as release, patch.object(
        scheduler, "finalize_run_record"
    ) as finalize:
        assert scheduler.run_scrapers("GITHUB_ACTIONS") is None
        release.assert_called_once_with("run", ctx["locks"])
        assert finalize.call_args.kwargs["status_override"] == "FAILED"


def test_lost_lease_stops_delivery():
    event = {"event_id": "digest", "locked_by": "old", "payload": {"chunks": [{"text": "x"}]}}
    with patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "t", "TELEGRAM_CHAT_ID": "1"}), patch.object(
        outbox, "notification_outbox_collection"
    ) as db, patch.object(outbox, "_post_telegram_message") as post:
        db.update_one.return_value.matched_count = 0
        assert outbox.process_outbox_event(event) == "RETRY"
        post.assert_not_called()


def test_digest_idempotent_per_run():
    with patch.object(outbox, "notification_outbox_collection") as db:
        jobs = [{"company": "Plane", "title": "Developer"}]
        assert outbox.enqueue_digest_event("r", jobs) == outbox.enqueue_digest_event("r", jobs)
        assert db.update_one.call_args.args[0] == {"event_id": "digest-r"}
        assert "$setOnInsert" in db.update_one.call_args.args[1]


def test_github_actions_entrypoint_to_telegram(monkeypatch):
    """Exercise CLI, shared coordinator, board reader, pipeline and outbox without external I/O."""
    import test as runner
    import pipeline
    import scheduler
    import notifier
    from adapters import boards

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "test-chat")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setattr(scheduler, "run_all_scrapers", runner.run_all_scrapers)
    acquire = MagicMock(return_value="held")
    release = MagicMock()
    monkeypatch.setattr(coordinator, "acquire_execution_lock", acquire)
    monkeypatch.setattr(coordinator, "release_execution_lock", release)
    for key in list(vars(runner)):
        if key.startswith("scrape_"):
            monkeypatch.setattr(runner, key, lambda metrics: metrics.finish())
    monkeypatch.setattr(runner, "load_active_workday_companies", lambda: [])
    monkeypatch.setattr(runner, "COMPANIES", {"Plane": runner.COMPANIES["Plane"]})
    monkeypatch.setattr(boards, "read_json", lambda url: {"jobs": [{
        "id": "test-1", "title": "Software Engineer Intern", "location": "India",
        "jobUrl": "https://example.org/job", "workplaceType": "Remote",
    }]})
    jobs = MagicMock()
    jobs.update_one.return_value.upserted_id = "test-1"
    monkeypatch.setattr(pipeline, "jobs_collection", jobs)
    storage = MagicMock()
    queued = []

    def store(query, change, **kwargs):
        if "$setOnInsert" in change:
            queued.append(change["$setOnInsert"])
        return MagicMock(matched_count=1)

    storage.update_one.side_effect = store
    storage.find_one_and_update.side_effect = lambda *a, **kw: queued.pop() if queued else None
    storage.find_one.return_value = None
    monkeypatch.setattr(outbox, "notification_outbox_collection", storage)
    post = MagicMock()
    post.return_value.status_code = 200
    post.return_value.json.return_value = {"ok": True}
    monkeypatch.setattr(notifier.requests, "post", post)
    runner.main()
    assert acquire.call_count == release.call_count == 2
    assert jobs.update_one.call_args.args[1]["$set"]["career_stage"] == "Internship"
    post.assert_called_once()
    assert "Software Engineer Intern" in post.call_args.kwargs["json"]["text"]
    assert storage.update_one.call_args.args[1]["$set"]["status"] == "DELIVERED"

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

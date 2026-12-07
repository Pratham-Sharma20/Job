from unittest.mock import MagicMock
import pytest

from scrapers.workday.client import (
    WorkdayBlockedError,
    WorkdayClient,
    WorkdayTransientError,
)


def _company():
    return {
        "company": "Nvidia",
        "origin": "https://nvidia.wd5.myworkdayjobs.com",
        "host": "nvidia.wd5.myworkdayjobs.com",
        "tenant": "nvidia",
        "site": "NVIDIAExternalCareerSite",
    }


def _mock_resp(status_code=200, json_data=None, text="", headers=None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    resp.url = "https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs"
    resp.headers = headers or {"Content-Type": "application/json"}
    if json_data is not None:
        resp.json.return_value = json_data
    return resp


def test_robots_disallow_fails_closed():
    session = MagicMock()
    session.headers = {}
    session.get.return_value = _mock_resp(
        status_code=200,
        text="User-agent: *\nDisallow: /wday/cxs/\n",
        headers={"Content-Type": "text/plain"},
    )
    client = WorkdayClient(_company(), session=session)
    assert client.check_access_policy() is False


def test_robots_network_error_fails_closed():
    session = MagicMock()
    session.headers = {}
    session.get.side_effect = RuntimeError("network down")
    client = WorkdayClient(_company(), session=session)
    assert client.check_access_policy() is False


def test_403_raises_blocked_without_retry():
    session = MagicMock()
    session.headers = {}
    session.post.return_value = _mock_resp(status_code=403)
    client = WorkdayClient(_company(), session=session)

    with pytest.raises(WorkdayBlockedError):
        client.search_jobs(offset=0)
    assert session.post.call_count == 1


def test_429_raises_blocked_with_retry_after():
    session = MagicMock()
    session.headers = {}
    session.post.return_value = _mock_resp(status_code=429, headers={"Retry-After": "60"})
    client = WorkdayClient(_company(), session=session)

    with pytest.raises(WorkdayBlockedError) as exc_info:
        client.search_jobs(offset=0)
    assert exc_info.value.retry_after == "60"
    assert session.post.call_count == 1


def test_500_retries_and_succeeds():
    session = MagicMock()
    session.headers = {}
    session.post.side_effect = [
        _mock_resp(status_code=500),
        _mock_resp(status_code=200, json_data={"total": 1, "jobPostings": []}),
    ]
    client = WorkdayClient(_company(), session=session)
    data = client.search_jobs(offset=0)
    assert data["total"] == 1
    assert session.post.call_count == 2

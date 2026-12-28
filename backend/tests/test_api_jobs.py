import sys
from unittest.mock import MagicMock, patch

if "db" not in sys.modules:
    sys.modules["db"] = MagicMock()

import app as flask_app


def test_health_and_ready_endpoints():
    client = flask_app.app.test_client()
    res_health = client.get("/health")
    assert res_health.status_code == 200
    assert res_health.get_json()["status"] == "ok"

    with patch.object(flask_app, "mongo_client") as mock_mc:
        mock_mc.admin.command.return_value = {"ok": 1}
        res_ready = client.get("/ready")
        assert res_ready.status_code == 200


def test_manual_scrape_conflict_and_auth():
    client = flask_app.app.test_client()

    # Auth required when ADMIN_API_TOKEN is set
    with patch.dict("os.environ", {"ADMIN_API_TOKEN": "secret-token"}):
        assert client.post("/scrape").status_code == 401
        assert client.post("/scrape", headers={"Authorization": "Bearer wrong"}).status_code == 403

        with patch.object(flask_app, "acquire_run_locks", return_value=None):
            res_conflict = client.post("/scrape", headers={"Authorization": "Bearer secret-token"})
            assert res_conflict.status_code == 409

        with patch.object(flask_app, "acquire_run_locks", return_value={"run_id": "manual-1", "locks": ["full_scraper"]}), \
             patch.object(flask_app, "create_run_record"), \
             patch.object(flask_app.threading, "Thread") as mock_thread:
            res_ok = client.post("/scrape", headers={"Authorization": "Bearer secret-token"})
            assert res_ok.status_code == 202
            assert res_ok.get_json()["run_id"] == "manual-1"
            mock_thread.return_value.start.assert_called_once()


def test_jobs_pagination_and_validation():
    client = flask_app.app.test_client()

    # Invalid page/limit/sort_by return 400
    assert client.get("/jobs?page=0").status_code == 400
    assert client.get("/jobs?limit=500").status_code == 400
    assert client.get("/jobs?sort_by=__proto__").status_code == 400

    with patch.object(flask_app, "jobs_collection") as mock_jobs:
        mock_jobs.count_documents.return_value = 30
        cursor = MagicMock()
        cursor.sort.return_value = cursor
        cursor.skip.return_value = cursor
        cursor.limit.return_value = [{"job_id": "1", "title": "SWE"}]
        mock_jobs.find.return_value = cursor

        res = client.get("/jobs?page=2&limit=10&country=India")
        assert res.status_code == 200
        body = res.get_json()
        assert body["success"] is True
        assert body["pagination"]["page"] == 2
        assert body["pagination"]["total_pages"] == 3
        assert body["pagination"]["has_next"] is True
        assert body["pagination"]["has_previous"] is True


def test_dashboard_filters_and_company_facets():
    with patch.object(flask_app, "jobs_collection") as jobs:
        jobs.count_documents.return_value = 13
        jobs.distinct.return_value = ["Zeta", "Certa", "Plane"]
        cursor = jobs.find.return_value
        cursor.sort.return_value = cursor
        cursor.skip.return_value = cursor
        cursor.limit.return_value = [{"title": "SDE I"}]
        response = flask_app.app.test_client().get(
            "/jobs?page=2&limit=12&company=Zeta&company=Plane&startup=1&remote_india=1&early=1&q=Pune&facets=1"
        )
        query = jobs.count_documents.call_args.args[0]
        assert query["company"] == {"$in": ["Zeta", "Plane"]}
        assert query["company_tags"] == "startup" and query["work_site"] == "Remote"
        assert query["india_eligibility"] == "ELIGIBLE"
        assert "Internship" in query["career_stage"]["$in"]
        assert any("location" in condition for condition in query["$or"])
        cursor.skip.assert_called_once_with(12)
        cursor.limit.assert_called_once_with(12)
        assert response.json["companies"] == ["Certa", "Plane", "Zeta"]
        assert response.json["pagination"]["total_pages"] == 2
        jobs.find.return_value = [{"job_id": "1"}]
        assert flask_app.app.test_client().get("/jobs").json == [{"job_id": "1"}]


def test_health_admin_token():
    with patch.dict("os.environ", {"ADMIN_API_TOKEN": "secret"}):
        assert flask_app.app.test_client().get("/admin/sources").status_code == 401

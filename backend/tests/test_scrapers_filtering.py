import glob
import importlib
import os
import sys
import unittest
from unittest.mock import patch, MagicMock

# Stub db before importing pipeline/scrapers so tests run without MongoDB network access
if "db" not in sys.modules:
    sys.modules["db"] = MagicMock()

from pipeline import PipelineMetrics, process_jobs_batch
from adapters.greenhouse import scrape_greenhouse_board
from adapters.lever import scrape_lever_board
from adapters.kula import scrape_kula_board
from adapters.workday import scrape_workday_instance
from scrapers.amd import scrape_amd
from scrapers.freshworks import scrape_freshworks
from scrapers.swiggy import scrape_swiggy
from scrapers.microsoft import scrape_microsoft
from scrapers.paypal import scrape_paypal


class TestScrapersFiltering(unittest.TestCase):

    def test_all_47_scraper_modules_importable_with_scrape_fn(self):
        scraper_files = sorted(glob.glob(os.path.join(os.path.dirname(__file__), "..", "scrapers", "*.py")))
        self.assertEqual(len(scraper_files), 47, f"Expected 47 scrapers, found {len(scraper_files)}")

        for path in scraper_files:
            mod_name = os.path.splitext(os.path.basename(path))[0]
            with self.subTest(scraper=mod_name):
                mod = importlib.import_module(f"scrapers.{mod_name}")
                fn_name = f"scrape_{mod_name}"
                self.assertTrue(
                    hasattr(mod, fn_name) and callable(getattr(mod, fn_name)),
                    f"Missing callable {fn_name} in scrapers.{mod_name}",
                )

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    def test_batch_pipeline_accepts_swe_sde_and_senior_regardless_of_experience(self, mock_notify, mock_db):
        mock_result = MagicMock()
        mock_result.upserted_id = "new_id"
        mock_db.update_one.return_value = mock_result

        raw_jobs = [
            {"company": "TestCo", "title": "Software Engineer", "location": "Bengaluru, India", "link": "https://ex.com/1", "experience_text": "3-5 years"},
            {"company": "TestCo", "title": "SWE II", "location": "Hyderabad, India", "link": "https://ex.com/2", "min_exp": 2, "max_exp": 4},
            {"company": "TestCo", "title": "SDE III", "location": "Pune, India", "link": "https://ex.com/3", "min_exp": 5},
            {"company": "TestCo", "title": "Senior Software Engineer", "location": "Chennai, India", "link": "https://ex.com/4", "experience_text": "5+ years"},
            {"company": "TestCo", "title": "DevOps Engineer", "location": "Noida, India", "link": "https://ex.com/5"},
            {"company": "TestCo", "title": "Site Reliability Engineer (SRE)", "location": "Mumbai, India", "link": "https://ex.com/6"},
            {"company": "TestCo", "title": "Software Development Engineer in Test (SDET)", "location": "Bengaluru, India", "link": "https://ex.com/7"},
            {"company": "TestCo", "title": "Product Manager", "location": "Bengaluru, India", "link": "https://ex.com/8"},
            {"company": "TestCo", "title": "HR Intern", "location": "Bengaluru, India", "link": "https://ex.com/9"},
            {"company": "TestCo", "title": "Sales Executive", "location": "Delhi, India", "link": "https://ex.com/10"},
        ]

        metrics = PipelineMetrics("BatchCheck")
        saved = process_jobs_batch(raw_jobs, metrics)
        saved_titles = [j["title"] for j in saved]

        self.assertEqual(len(saved), 7)
        self.assertIn("Software Engineer", saved_titles)
        self.assertIn("SWE II", saved_titles)
        self.assertIn("SDE III", saved_titles)
        self.assertIn("Senior Software Engineer", saved_titles)
        self.assertIn("DevOps Engineer", saved_titles)
        self.assertIn("Site Reliability Engineer (SRE)", saved_titles)
        self.assertIn("Software Development Engineer in Test (SDET)", saved_titles)
        self.assertNotIn("Product Manager", saved_titles)
        self.assertNotIn("HR Intern", saved_titles)
        self.assertNotIn("Sales Executive", saved_titles)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("adapters.greenhouse.requests.get")
    def test_greenhouse_adapter_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id1")
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "jobs": [
                {"id": 1, "title": "Software Engineer", "location": {"name": "Bengaluru, India"}, "absolute_url": "https://gh.io/1", "updated_at": ""},
                {"id": 2, "title": "SDE II", "location": {"name": "Hyderabad, India"}, "absolute_url": "https://gh.io/2", "updated_at": ""},
                {"id": 3, "title": "Account Executive", "location": {"name": "Bengaluru, India"}, "absolute_url": "https://gh.io/3", "updated_at": ""},
                {"id": 4, "title": "Software Engineer", "location": {"name": "San Francisco, CA"}, "absolute_url": "https://gh.io/4", "updated_at": ""},
            ]
        }
        mock_get.return_value = mock_resp

        m = scrape_greenhouse_board("TestGH", "testgh", india_only=True)
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 2)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("adapters.lever.requests.get")
    def test_lever_adapter_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id2")
        mock_resp = MagicMock()
        mock_resp.json.return_value = [
            {"id": "l1", "text": "Senior Software Engineer", "categories": {"location": "Bengaluru"}, "hostedUrl": "https://lever.co/1", "createdAt": 0, "descriptionPlain": ""},
            {"id": "l2", "text": "SWE - Backend", "categories": {"location": "Mumbai, India"}, "hostedUrl": "https://lever.co/2", "createdAt": 0, "descriptionPlain": ""},
            {"id": "l3", "text": "Talent Acquisition Specialist", "categories": {"location": "Bengaluru"}, "hostedUrl": "https://lever.co/3", "createdAt": 0, "descriptionPlain": ""},
        ]
        mock_get.return_value = mock_resp

        m = scrape_lever_board("TestLever", "testlever")
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 2)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("adapters.workday.requests.post")
    def test_workday_adapter_filtering(self, mock_post, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id3")
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "total": 3,
            "jobPostings": [
                {"externalPath": "/job/1", "title": "Software Development Engineer", "locationsText": "Bangalore, India", "postedOn": ""},
                {"externalPath": "/job/2", "title": "QA Automation Engineer", "locationsText": "Pune, India", "postedOn": ""},
                {"externalPath": "/job/3", "title": "Financial Analyst", "locationsText": "Bangalore, India", "postedOn": ""},
            ],
        }
        mock_post.return_value = mock_resp

        m = scrape_workday_instance("TestWD", "https://wd.example.com", "t", "s", search_queries=["software"])
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 2)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.swiggy.requests.post")
    def test_swiggy_scraper_keeps_experienced_sde(self, mock_post, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id4")
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "reqDetailsBOList": [
                {"reqId": "101", "reqTitle": "SDE II", "expMin": 2, "expMax": 5, "location": "Bengaluru, India", "approvedOn": "", "jdDisplay": ""},
                {"reqId": "102", "reqTitle": "Senior Software Engineer", "expMin": 4, "expMax": 8, "location": "Bengaluru, India", "approvedOn": "", "jdDisplay": ""},
                {"reqId": "103", "reqTitle": "City Operations Manager", "expMin": 1, "expMax": 3, "location": "Bengaluru, India", "approvedOn": "", "jdDisplay": ""},
            ]
        }
        mock_post.return_value = mock_resp

        m = scrape_swiggy()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 2)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.freshworks.requests.get")
    def test_freshworks_scraper_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id5")
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "totalFound": 3,
            "content": [
                {"id": "fw1", "name": "Software Engineer", "location": {"city": "Chennai", "country": "IN", "fullLocation": "Chennai, India"}},
                {"id": "fw2", "name": "Node.js Developer", "location": {"city": "Bengaluru", "country": "IN", "fullLocation": "Bengaluru, India"}},
                {"id": "fw3", "name": "Product Marketing Manager", "location": {"city": "Chennai", "country": "IN", "fullLocation": "Chennai, India"}},
            ],
        }
        mock_get.return_value = mock_resp

        m = scrape_freshworks()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 2)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.amd.requests.get")
    def test_amd_scraper_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id6")
        empty_resp = MagicMock(status_code=200)
        empty_resp.json.return_value = {"jobs": []}
        first_resp = MagicMock(status_code=200)
        first_resp.json.return_value = {
            "jobs": [
                {"data": {"req_id": "amd1", "title": "Software Engineer", "city": "Bengaluru", "country": "India"}},
                {"data": {"req_id": "amd2", "title": "Systems Engineer", "city": "Hyderabad", "country": "India"}},
                {"data": {"req_id": "amd3", "title": "HR Business Partner", "city": "Bengaluru", "country": "India"}},
            ]
        }
        mock_get.side_effect = [first_resp] + [empty_resp] * 20

        m = scrape_amd()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 2)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.microsoft.requests.get")
    def test_microsoft_scraper_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id7")
        empty_resp = MagicMock(status_code=200)
        empty_resp.json.return_value = {"data": {"positions": []}}
        first_resp = MagicMock(status_code=200)
        first_resp.json.return_value = {
            "data": {
                "positions": [
                    {"id": "ms1", "title": "Software Engineer", "location": "Hyderabad, India", "positionUrl": "/careers/job/ms1"},
                    {"id": "ms2", "title": "SWE II", "location": "Bengaluru, India", "positionUrl": "/careers/job/ms2"},
                    {"id": "ms3", "title": "Technical Program Manager", "location": "Bengaluru, India", "positionUrl": "/careers/job/ms3"},
                ]
            }
        }
        mock_get.side_effect = [first_resp] + [empty_resp] * 60

        m = scrape_microsoft()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 2)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.paypal.requests.get")
    def test_paypal_scraper_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id8")
        empty_resp = MagicMock(status_code=200)
        empty_resp.json.return_value = {"data": {"positions": []}}
        first_resp = MagicMock(status_code=200)
        first_resp.json.return_value = {
            "data": {
                "positions": [
                    {"id": "pp1", "name": "SDE 2", "locations": ["Bengaluru, India"], "positionUrl": "/careers/job/pp1"},
                    {"id": "pp2", "name": "Java Developer", "locations": ["Chennai, India"], "positionUrl": "/careers/job/pp2"},
                    {"id": "pp3", "name": "Risk Analyst", "locations": ["Chennai, India"], "positionUrl": "/careers/job/pp3"},
                ]
            }
        }
        mock_get.side_effect = [first_resp] + [empty_resp] * 20

        m = scrape_paypal()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 2)


if __name__ == "__main__":
    unittest.main()

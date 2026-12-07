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
from scrapers.jpmorgan import scrape_jpmorgan
from scrapers.goldman_sachs import scrape_goldman_sachs
from scrapers.bloomberg import scrape_bloomberg
from scrapers.nutanix import scrape_nutanix
from scrapers.deloitte import scrape_deloitte
from scrapers.cognizant import scrape_cognizant
from adapters.linkedin_guest import scrape_linkedin_guest_company
from adapters.successfactors import scrape_successfactors_site
from company_domains import COMPANY_DOMAINS
from companies import COMPANIES


class TestScrapersFiltering(unittest.TestCase):

    def test_all_scraper_modules_importable_with_scrape_fn(self):
        scraper_files = sorted(glob.glob(os.path.join(os.path.dirname(__file__), "..", "scrapers", "*.py")))
        self.assertEqual(len(scraper_files), 59, f"Expected 59 scrapers, found {len(scraper_files)}")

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

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.jpmorgan.requests.get")
    def test_jpmorgan_scraper_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id9")
        empty_resp = MagicMock(status_code=200)
        empty_resp.json.return_value = {"items": [{"requisitionList": [], "TotalJobsCount": 0}]}
        first_resp = MagicMock(status_code=200)
        first_resp.json.return_value = {
            "items": [{
                "TotalJobsCount": 3,
                "requisitionList": [
                    {"Id": "jp1", "Title": "Lead Software Engineer - Java Full Stack, React", "PrimaryLocation": "Bengaluru, Karnataka, India", "PostedDate": "2026-12-01", "ShortDescriptionStr": ""},
                    {"Id": "jp2", "Title": "Software Engineer II", "PrimaryLocation": "Hyderabad, Telangana, India", "PostedDate": "2026-12-01", "ShortDescriptionStr": ""},
                    {"Id": "jp3", "Title": "Executive Director, Asia Corporate Tax", "PrimaryLocation": "Mumbai, Maharashtra, India", "PostedDate": "2026-12-01", "ShortDescriptionStr": ""},
                ],
            }]
        }
        mock_get.side_effect = [first_resp] + [empty_resp] * 20

        m = scrape_jpmorgan()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 2)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.goldman_sachs.requests.post")
    def test_goldman_sachs_scraper_filtering(self, mock_post, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id10")
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "data": {
                "roleSearch": {
                    "totalCount": 3,
                    "items": [
                        {"roleId": "gs1", "jobTitle": "Software Engineer - Vice President", "corporateTitle": "Vice President", "locations": [{"city": "Bengaluru", "state": "Karnataka", "country": "India"}], "externalSource": {"sourceId": "1001"}},
                        {"roleId": "gs2", "jobTitle": "Platform Engineer", "corporateTitle": "Associate", "locations": [{"city": "Hyderabad", "state": "Telangana", "country": "India"}], "externalSource": {"sourceId": "1002"}},
                        {"roleId": "gs3", "jobTitle": "Investment Banking Analyst", "corporateTitle": "Analyst", "locations": [{"city": "Mumbai", "state": "Maharashtra", "country": "India"}], "externalSource": {"sourceId": "1003"}},
                    ],
                }
            }
        }
        mock_post.return_value = mock_resp

        m = scrape_goldman_sachs()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 1)  # Platform Engineer passes; "Vice President" is excluded as non-IC

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.bloomberg.requests.get")
    def test_bloomberg_scraper_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id11")
        html = """
        <html><body>
          <article class="article--result">
            <a href="https://bloomberg.avature.net/careers/JobDetail/Senior-Software-Engineer/46001">Senior Software Engineer</a>
            <div class="article__header__text__subtitle">Pune, India</div>
          </article>
          <article class="article--result">
            <a href="https://bloomberg.avature.net/careers/JobDetail/Enterprise-Sales-Manager/46002">Enterprise Sales Manager</a>
            <div class="article__header__text__subtitle">Mumbai, Maharashtra, India</div>
          </article>
          <article class="article--result">
            <a href="https://bloomberg.avature.net/careers/JobDetail/Software-Engineer/46003">Software Engineer</a>
            <div class="article__header__text__subtitle">New York, United States</div>
          </article>
        </body></html>
        """
        empty_html = "<html><body></body></html>"
        first_resp = MagicMock(status_code=200, text=html)
        empty_resp = MagicMock(status_code=200, text=empty_html)
        mock_get.side_effect = [first_resp] + [empty_resp] * 10

        m = scrape_bloomberg()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 1)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.nutanix.requests.get")
    def test_nutanix_scraper_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id12")
        xml_payload = """<?xml version="1.0" encoding="utf-8"?>
        <source>
          <job>
            <requisitionid>ntx1</requisitionid>
            <title>Staff Software Engineer - Distributed Systems</title>
            <city>Bengaluru</city><state>Karnataka</state><country>India</country>
            <url>https://careers.nutanix.com/en/jobs/1/staff-swe</url>
            <experienceLevel>5+ years</experienceLevel>
          </job>
          <job>
            <requisitionid>ntx2</requisitionid>
            <title>Manager, Worldwide Support</title>
            <city>Pune</city><state>Maharashtra</state><country>India</country>
            <url>https://careers.nutanix.com/en/jobs/2/manager</url>
          </job>
          <job>
            <requisitionid>ntx3</requisitionid>
            <title>Software Engineer</title>
            <city>San Jose</city><state>CA</state><country>United States</country>
            <url>https://careers.nutanix.com/en/jobs/3/us-swe</url>
          </job>
        </source>
        """
        mock_get.return_value = MagicMock(status_code=200, text=xml_payload)

        m = scrape_nutanix()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 3)
        self.assertEqual(m.qualified, 1)

    def test_new_ats_companies_configured(self):
        expected = [
            "MongoDB", "Postman", "Samsung R&D",
            "Wipro", "HCLTech",
            "OYO", "NoBroker", "MakeMyTrip", "Practo",
        ]
        for company in expected:
            self.assertIn(company, COMPANIES)

    def test_enterprise_it_consulting_no_linkedin_guest(self):
        enterprise_companies = COMPANY_DOMAINS["Enterprise IT & Consulting"]
        self.assertEqual(len(enterprise_companies), 10)
        for company in enterprise_companies:
            cfg = COMPANIES.get(company)
            if cfg:
                self.assertNotEqual(
                    cfg.get("provider"),
                    "linkedin_guest",
                    f"{company} must not use linkedin_guest",
                )
        self.assertEqual(COMPANIES["Wipro"]["provider"], "successfactors")
        self.assertEqual(COMPANIES["HCLTech"]["provider"], "successfactors")

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.deloitte.requests.get")
    def test_deloitte_scraper_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id13")
        html = """
        <html><body>
          <article class="article--result">
            <a href="https://apply.deloitte.com/en_US/careers/JobDetail/Software-Engineer/1001">Software Engineer - Java</a>
            <div class="article__header__text__subtitle">Bengaluru, India</div>
          </article>
          <article class="article--result">
            <a href="https://apply.deloitte.com/en_US/careers/JobDetail/Tax-Consultant/1002">Tax Consultant</a>
            <div class="article__header__text__subtitle">Mumbai, India</div>
          </article>
        </body></html>
        """
        mock_get.return_value = MagicMock(status_code=200, text=html)
        m = scrape_deloitte()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 2)
        self.assertEqual(m.qualified, 1)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("scrapers.cognizant.requests.get")
    def test_cognizant_scraper_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id14")
        html = """
        <html><body>
          <ul>
            <li><a href="/india-en/jobs/001/full-stack-developer/">Full Stack Developer</a> | Chennai, Tamil Nadu, India</li>
            <li><a href="/india-en/jobs/002/hr-executive/">HR Executive</a> | Pune, Maharashtra, India</li>
          </ul>
        </body></html>
        """
        empty_html = "<html><body></body></html>"
        mock_get.side_effect = [MagicMock(status_code=200, text=html)] + [MagicMock(status_code=200, text=empty_html)] * 25
        m = scrape_cognizant()
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 2)
        self.assertEqual(m.qualified, 1)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    @patch("adapters.linkedin_guest.requests.get")
    def test_linkedin_guest_adapter_filtering(self, mock_get, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="id15")
        html = """
        <ul>
          <li>
            <h3 class="base-search-card__title">Senior Software Engineer</h3>
            <h4 class="base-search-card__subtitle">Wipro</h4>
            <span class="job-search-card__location">Bengaluru, Karnataka, India</span>
            <a class="base-card__full-link" href="https://in.linkedin.com/jobs/view/swe-12345">Apply</a>
          </li>
          <li>
            <h3 class="base-search-card__title">Business Development Manager</h3>
            <h4 class="base-search-card__subtitle">Wipro</h4>
            <span class="job-search-card__location">Mumbai, India</span>
            <a class="base-card__full-link" href="https://in.linkedin.com/jobs/view/bdm-67890">Apply</a>
          </li>
        </ul>
        """
        mock_get.side_effect = [MagicMock(status_code=200, text=html)] + [MagicMock(status_code=200, text="")] * 20
        m = scrape_linkedin_guest_company("Wipro", match_tokens=["wipro"], search_terms=["software engineer"])
        self.assertEqual(m.status, "SUCCESS")
        self.assertEqual(m.fetched, 2)
        self.assertEqual(m.qualified, 1)


if __name__ == "__main__":
    unittest.main()

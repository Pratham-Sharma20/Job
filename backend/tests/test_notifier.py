import sys
import unittest
from unittest.mock import patch, MagicMock

if "db" not in sys.modules:
    sys.modules["db"] = MagicMock()

from company_domains import get_company_domain, filter_jobs_by_domain_and_company
from notifier import build_domain_digest_messages, send_grouped_telegram_digest
from pipeline import PipelineMetrics, process_single_job


class TestNotifierDigest(unittest.TestCase):

    def test_company_domain_mapping(self):
        self.assertEqual(get_company_domain("Google"), "Big Tech & Global Product")
        self.assertEqual(get_company_domain("JPMorgan"), "Fintech, Quant & Finance")
        self.assertEqual(get_company_domain("Swiggy"), "Indian Consumer & SaaS")
        self.assertEqual(get_company_domain("MongoDB"), "Cloud, Data & Semiconductors")
        self.assertEqual(get_company_domain("TCS"), "Enterprise IT & Consulting")
        self.assertEqual(get_company_domain("UnknownStartupXYZ"), "Other")

    def test_domain_and_secondary_company_filter(self):
        jobs = [
            {"company": "Google", "title": "Software Engineer", "location": "Bengaluru", "apply_link": "https://g.co/1"},
            {"company": "Microsoft", "title": "SDE II", "location": "Hyderabad", "apply_link": "https://ms.com/1"},
            {"company": "TCS", "title": "Software Developer", "location": "Pune", "apply_link": "https://tcs.com/1"},
        ]

        # Primary domain filter only
        big_tech = filter_jobs_by_domain_and_company(jobs, allowed_domains=["Big Tech & Global Product"])
        self.assertEqual([j["company"] for j in big_tech], ["Google", "Microsoft"])

        # Primary domain + secondary company-specific include filter
        only_google = filter_jobs_by_domain_and_company(
            jobs,
            allowed_domains=["Big Tech & Global Product"],
            allowed_companies=["Google"],
        )
        self.assertEqual([j["company"] for j in only_google], ["Google"])

        # Secondary company-specific exclude filter
        excl_ms = filter_jobs_by_domain_and_company(
            jobs,
            allowed_domains=["Big Tech & Global Product"],
            excluded_companies=["Microsoft"],
        )
        self.assertEqual([j["company"] for j in excl_ms], ["Google"])

    def test_build_domain_digest_messages_with_expandable_blocks_and_keyboard(self):
        jobs = [
            {"company": "Google", "title": "Software Engineer", "location": "Bengaluru", "apply_link": "https://g.co/1"},
            {"company": "Google", "title": "Senior Software Engineer", "location": "Hyderabad", "apply_link": "https://g.co/2"},
            {"company": "Swiggy", "title": "SDE II", "location": "Bengaluru", "apply_link": "https://swiggy.com/1"},
        ]

        msgs = build_domain_digest_messages(jobs, frontend_url="https://jobs.example.com")
        self.assertEqual(len(msgs), 2)

        big_tech_msg = msgs[0]
        self.assertEqual(big_tech_msg["domain"], "Big Tech & Global Product")
        self.assertIn("<blockquote expandable>", big_tech_msg["text"])
        self.assertIn("Google", big_tech_msg["text"])
        self.assertIsNotNone(big_tech_msg["reply_markup"])
        self.assertEqual(
            big_tech_msg["reply_markup"]["inline_keyboard"][0][0]["url"],
            "https://jobs.example.com/?company=Google",
        )

    def test_build_domain_digest_chunks_large_domains(self):
        jobs = [
            {
                "company": f"Company{i:02d}",
                "title": "Senior Software Engineer - Distributed Systems & Cloud Infrastructure",
                "location": "Bengaluru, Karnataka, India",
                "apply_link": f"https://example.com/jobs/{i}/apply-now",
            }
            for i in range(40)
        ]

        msgs = build_domain_digest_messages(jobs)
        self.assertGreater(len(msgs), 1)
        for m in msgs:
            self.assertLessEqual(len(m["text"]), 4096)

    @patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "tok", "TELEGRAM_CHAT_ID": "123"})
    @patch("notifier.requests.post")
    def test_send_grouped_telegram_digest(self, mock_post):
        mock_post.return_value = MagicMock(status_code=200)
        mock_post.return_value.json.return_value = {"ok": True}
        jobs = [
            {"company": "Google", "title": "Software Engineer", "location": "Bengaluru", "apply_link": "https://g.co/1"},
            {"company": "TCS", "title": "Software Developer", "location": "Pune", "apply_link": "https://tcs.com/1"},
        ]
        sent = send_grouped_telegram_digest(jobs)
        self.assertEqual(sent, 2)
        self.assertEqual(mock_post.call_count, 2)

    @patch("pipeline.jobs_collection")
    @patch("pipeline.send_telegram_notification")
    def test_pipeline_defers_notification_when_configured(self, mock_notify, mock_db):
        mock_db.update_one.return_value = MagicMock(upserted_id="new_mongo_id")
        metrics = PipelineMetrics("Google", defer_notifications=True)
        raw = {
            "company": "Google",
            "title": "Software Engineer",
            "location": "Bengaluru, India",
            "link": "https://g.co/1",
        }
        saved = process_single_job(raw, metrics)
        self.assertIsNotNone(saved)
        self.assertEqual(saved["domain"], "Big Tech & Global Product")
        self.assertEqual(len(metrics.new_job_docs), 1)
        mock_notify.assert_not_called()


if __name__ == "__main__":
    unittest.main()


def test_single_large_company_split_preserves_jobs():
    jobs = [{"company": "Plane", "title": "SDE & AI " + str(i), "location": "Pune",
             "apply_link": f"https://example.org/{i}"} for i in range(200)]
    messages = build_domain_digest_messages(jobs)
    assert len(messages) > 1
    assert all(len(m["text"]) <= 3800 and m["text"].endswith("</blockquote>") for m in messages)
    assert sum(m["text"].count("SDE &amp; AI") for m in messages) == len(jobs)


def test_telegram_response_and_rate_limit():
    from notifier import _post_telegram_message
    with patch("notifier.requests.post") as post, patch("notifier.time.sleep") as sleep:
        limited = MagicMock(status_code=429)
        limited.json.return_value = {"parameters": {"retry_after": 2}}
        response = MagicMock(status_code=200)
        response.json.return_value = {"ok": True}
        post.side_effect = [limited, response, response]
        assert _post_telegram_message("token", "chat", "test")
        sleep.assert_called_once_with(2)
        response.json.return_value = {"ok": False}
        assert not _post_telegram_message("token", "chat", "test")

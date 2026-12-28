import unittest
from filters import (
    evaluate_job,
    is_india_location,
    get_technical_track,
    is_target_job_title,
    normalize_title,
)


class TestFilters(unittest.TestCase):

    def test_title_normalization(self):
        self.assertEqual(normalize_title("  SDE-II / Full-Stack (Backend) "), "sde ii full stack backend")
        self.assertEqual(normalize_title("Node.js Developer"), "nodejs developer")
        self.assertEqual(normalize_title("Site Reliability Engineer (SRE)"), "site reliability engineer sre")

    def test_core_software_engineering_titles(self):
        core_titles = [
            "Software Engineer",
            "Software Engineering - Core Systems",
            "Software Developer",
            "Software Development Engineer",
            "SDE",
            "SDE I",
            "SDE II",
            "SDE III",
            "SDE-2",
            "SWE",
            "SWE I",
            "SWE II",
            "SWE III",
            "Associate Software Engineer",
            "Junior Software Engineer",
            "Senior Software Engineer",
            "Sr. Software Engineer",
            "Full Stack Developer",
            "Full-Stack Engineer",
            "Backend Developer",
            "Back-End Engineer",
            "Frontend Developer",
            "Front-End Engineer",
        ]
        for title in core_titles:
            with self.subTest(title=title):
                res = evaluate_job(title=title, location="Bengaluru, India")
                self.assertTrue(res["valid"], f"Expected {title!r} to be valid, got {res}")
                self.assertEqual(res["reason"], "valid_title")

    def test_related_engineering_titles(self):
        related_titles = [
            "Application Developer",
            "Application Engineer",
            "Systems Engineer",
            "Platform Engineer",
            "Product Engineer",
            "Web Developer",
            "API Developer",
            "Cloud Software Engineer",
            "DevOps Engineer",
            "Site Reliability Engineer (SRE)",
            "SRE",
            "Java Developer",
            "Python Developer",
            "Node.js Developer",
            "React Developer",
            "Software Development Engineer in Test (SDET)",
            "SDET",
            "QA Automation Engineer",
            "Mobile Application Developer",
            "Android Developer",
            "iOS Developer",
            "Machine Learning Engineer",
            "Data Engineer",
        ]
        for title in related_titles:
            with self.subTest(title=title):
                res = evaluate_job(title=title, location="Hyderabad, India")
                self.assertTrue(res["valid"], f"Expected {title!r} to be valid, got {res}")
                self.assertEqual(res["reason"], "valid_title")

    def test_experience_is_not_an_exclusion_criterion(self):
        # 2+ years, 3+ years, 5+ years, and missing experience must all pass
        cases = [
            ("Software Engineer", 2, 4, "2-4 years"),
            ("Senior Software Engineer", 3, 6, "3-6 years"),
            ("SDE II", 3, None, "3+ years"),
            ("Backend Engineer", 5, 8, "5-8 years"),
            ("DevOps Engineer", None, None, ""),
            ("Software Engineer Intern", 0, 1, "0-1 years"),
        ]
        for title, min_exp, max_exp, exp_text in cases:
            with self.subTest(title=title, exp_text=exp_text):
                res = evaluate_job(
                    title=title,
                    location="Bangalore, Karnataka",
                    min_exp=min_exp,
                    max_exp=max_exp,
                    experience_text=exp_text,
                )
                self.assertTrue(res["valid"], f"Expected {title!r} ({exp_text}) to pass, got {res}")

    def test_negative_cases(self):
        # Unrelated job titles
        unrelated_titles = [
            "HR Intern",
            "Product Manager",
            "Technical Recruiter",
            "Sales Executive",
            "Marketing Manager",
            "Software Engineering Manager",
            "Director of Software Engineering",
            "Business Analyst",
        ]
        for title in unrelated_titles:
            with self.subTest(title=title):
                res = evaluate_job(title=title, location="Bengaluru, India")
                self.assertFalse(res["valid"], f"Expected {title!r} to be excluded, got {res}")
                self.assertEqual(res["reason"], "non_technical")

        # Non-India location
        res = evaluate_job(
            title="Software Engineer",
            location="San Francisco, CA",
            country="United States",
        )
        self.assertFalse(res["valid"])
        self.assertEqual(res["reason"], "non_india")


if __name__ == "__main__":
    unittest.main()


def test_career_stage():
    from filters import classify_career_stage as stage
    assert stage("Software Engineer Intern") == "Internship"
    assert stage("Software Engineer", "Intern") == "Internship"
    for title in ["SDE-I", "Junior Developer", "New Graduate Software Engineer", "Fresher SDE"]:
        assert stage(title) == "Entry level"
    assert stage("Software Engineer") == "Unspecified"
    for title in ["Staff Engineer", "Senior SDE I", "SDE II"]:
        assert stage(title) == "Experienced"
    assert stage("Junior Developer", min_exp=4) == "Experienced"

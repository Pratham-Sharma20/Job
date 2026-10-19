"""
Kula ATS Adapter.
Fetches jobs for Kula-hosted career boards (Slice, Acko, etc.) and forwards to the pipeline.
"""

import re
import requests
from typing import Optional
from pipeline import process_jobs_batch, PipelineMetrics


def _slugify(text: str) -> str:
    text = text.lower()
    text = re.sub(r'[^a-z0-9]+', '-', text).strip('-')
    return text


def scrape_kula_board(company: str, board: str, metrics: Optional[PipelineMetrics] = None):
    """Scrapes a specific Kula board and forwards raw jobs to pipeline."""
    if metrics is None:
        metrics = PipelineMetrics(f"{company} (Kula)")

    url = f"https://careers.kula.ai/api/internal/ats_job_posts?accountName={board}&page=1&type=ats_job_post.index&items=99"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "application/json"
    }

    try:
        res = requests.get(url, headers=headers, timeout=20)
        res.raise_for_status()
        data = res.json()
        job_posts = data.get("data", [])

        if not isinstance(job_posts, list):
            metrics.finish(status="ERROR", error_message="Unexpected response format")
            return metrics

        raw_jobs = []
        for post in job_posts:
            job_id = post.get("id")
            title = post.get("title") or ""
            ats_job = post.get("ats_job") or {}

            # Extract office/location
            offices = ats_job.get("offices") or []
            locations = []
            country = "India"
            for off in offices:
                loc = off.get("location") or off.get("name") or ""
                if loc:
                    locations.append(loc)
                if off.get("country"):
                    country = off.get("country")
            location_str = ", ".join(locations) if locations else "India"

            # Apply link on Kula
            slug = f"{job_id}-{_slugify(title)}"
            apply_link = f"https://careers.kula.ai/{board}/{slug}?jobs=true"

            raw_jobs.append({
                "job_id": f"kula-{board}-{job_id}",
                "company": company,
                "title": title,
                "location": location_str,
                "country": country,
                "apply_link": apply_link,
                "posted_date": str(post.get("launch_at") or ""),
                "description": ats_job.get("job_description", "")[:400],
                "source": "Kula",
            })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Kula for {company} ({board}): {e}")

    return metrics

"""
Hasura Careers Scraper.
Scrapes Hasura / PromptQL Gem ATS GraphQL endpoint directly with error isolation.
"""

import os
import sys
import json
import requests
from typing import Optional

backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics

GEM_GRAPHQL_URL = "https://jobs.gem.com/api/public/graphql/batch"


def scrape_hasura(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Hasura / PromptQL openings via Gem GraphQL API."""
    if metrics is None:
        metrics = PipelineMetrics("Hasura")

    raw_jobs = []
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Content-Type": "application/json",
            "Referer": "https://jobs.gem.com/promptql",
        }

        payload = [
            {
                "operationName": "JobBoardList",
                "variables": {"boardId": "promptql"},
                "query": """query JobBoardList($boardId: String!) {
  oatsExternalJobPostings(boardId: $boardId) {
    jobPostings {
      id
      extId
      title
      locations {
        id
        name
        city
        isoCountry
        isRemote
        extId
      }
      job {
        id
        department {
          id
          name
        }
        locationType
        employmentType
      }
    }
  }
}""",
            }
        ]

        res = requests.post(GEM_GRAPHQL_URL, json=payload, headers=headers, timeout=15)
        res.raise_for_status()

        data = res.json()
        if isinstance(data, list) and data:
            postings_data = (
                data[0]
                .get("data", {})
                .get("oatsExternalJobPostings", {})
                .get("jobPostings", [])
            )
        else:
            postings_data = []

        for p in postings_data:
            title = p.get("title", "")
            ext_id = p.get("extId") or p.get("id")
            locations = p.get("locations", [])
            loc_names = [loc.get("name") for loc in locations if loc.get("name")]
            location_str = ", ".join(loc_names) if loc_names else "Remote"

            is_india = any(
                k in loc.lower()
                for loc in loc_names
                for k in ["india", "bengaluru", "bangalore"]
            )

            apply_link = f"https://jobs.gem.com/promptql/job/{ext_id}"

            raw_jobs.append({
                "job_id": f"hasura-{ext_id}",
                "company": "Hasura",
                "title": title,
                "location": location_str,
                "country": "India" if is_india else location_str,
                "apply_link": apply_link,
                "source": "Hasura Gem ATS",
            })

        process_jobs_batch(raw_jobs, metrics)
        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Hasura: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_hasura()
    print(m.summary_line())

"""
Adobe Careers Scraper.
Scrapes official engineering and product job openings from Adobe Careers
(https://careers.adobe.com/us/en/c/engineering-and-product-jobs) via Phenom People ATS.
"""

import os
import sys
import time
import json
import requests
from typing import Optional, List, Dict, Any

# Ensure backend root is on sys.path
backend_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if backend_root not in sys.path:
    sys.path.insert(0, backend_root)

from pipeline import process_jobs_batch, PipelineMetrics


def extract_json_object(text: str, start_index: int) -> Optional[str]:
    """Extracts a JSON object from text starting at start_index by balancing braces."""
    stack = []
    in_string = False
    escape = False

    for i in range(start_index, len(text)):
        char = text[i]
        if not in_string:
            if char == '{':
                stack.append('{')
            elif char == '}':
                if not stack:
                    return None
                stack.pop()
                if not stack:
                    return text[start_index:i + 1]
            elif char == '"':
                in_string = True
        else:
            if escape:
                escape = False
            elif char == '\\':
                escape = True
            elif char == '"':
                in_string = False

    return None


def scrape_adobe(metrics: Optional[PipelineMetrics] = None) -> PipelineMetrics:
    """Scrapes Adobe India technical & early-career jobs and passes to central pipeline."""
    if metrics is None:
        metrics = PipelineMetrics("Adobe")

    base_url = "https://careers.adobe.com/us/en/c/engineering-and-product-jobs"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    }

    offset = 0
    total_hits = None
    max_pages = 10

    try:
        page_idx = 0
        while page_idx < max_pages:
            url = base_url if offset == 0 else f"{base_url}?from={offset}&s=1"
            res = requests.get(url, headers=headers, timeout=15)
            if res.status_code != 200:
                break

            search_str = "phApp.ddo = {"
            start_idx = res.text.find(search_str)
            if start_idx == -1:
                break

            start_idx += len("phApp.ddo = ")
            json_str = extract_json_object(res.text, start_idx)
            if not json_str:
                break

            ddo_json = json.loads(json_str)
            refine_search = ddo_json.get("eagerLoadRefineSearch", {})
            data = refine_search.get("data", {})

            if total_hits is None:
                total_hits = refine_search.get("totalHits", 0)

            jobs = data.get("jobs", [])
            if not jobs:
                break

            raw_jobs: List[Dict[str, Any]] = []
            for job in jobs:
                country = str(job.get("country") or "").strip()
                city_state_country = str(job.get("cityStateCountry") or "").strip()
                if country != "India" and "india" not in city_state_country.lower():
                    continue

                unique_id = str(job.get("jobId") or job.get("jobSeqNo") or "").strip()
                title = str(job.get("title") or "").strip()
                if not unique_id:
                    unique_id = f"adobe-{title.lower().replace(' ', '-')}"

                apply_url = str(job.get("applyUrl") or "").strip()
                if not apply_url:
                    seq = job.get("jobSeqNo", "")
                    apply_url = f"https://careers.adobe.com/us/en/job/{seq}" if seq else base_url

                raw_jobs.append({
                    "job_id": unique_id,
                    "company": "Adobe",
                    "title": title,
                    "location": city_state_country or "India",
                    "country": "India",
                    "experience_text": str(job.get("type") or job.get("experienceLevel") or ""),
                    "apply_link": apply_url,
                    "posted_date": str(job.get("postedDate") or ""),
                    "description": str(job.get("descriptionTeaser") or ""),
                    "source": "Adobe Careers",
                })

            if raw_jobs:
                process_jobs_batch(raw_jobs, metrics)

            offset += len(jobs)
            page_idx += 1
            if total_hits is not None and offset >= total_hits:
                break

            time.sleep(0.3)

        metrics.finish(status="SUCCESS")

    except Exception as e:
        metrics.finish(status="ERROR", error_message=str(e))
        print(f"Error scraping Adobe: {e}")

    return metrics


if __name__ == "__main__":
    m = scrape_adobe()
    print(m.summary_line())

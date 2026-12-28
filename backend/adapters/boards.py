"""Public job-board readers. No database or notification side effects."""
from html import unescape
import re
import requests
from time import sleep


def read_json(url, **params):
    for attempt in range(3):
        try:
            response = requests.get(url, params=params, timeout=25)
            response.raise_for_status()
            return response.json()
        except requests.HTTPError as exc:
            if exc.response.status_code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
            delay = exc.response.headers.get("Retry-After", "")
            if delay and (not delay.isdigit() or int(delay) > 30):
                raise
        except (requests.Timeout, requests.ConnectionError):
            if attempt == 2:
                raise
            delay = ""
        sleep(max(2 ** attempt, int(delay or 0)))


def ashby(board):
    data = read_json(f"https://api.ashbyhq.com/posting-api/job-board/{board}")
    for job in data["jobs"]:
        if not job.get("isListed", True):
            continue
        site = job.get("workplaceType") or ("Remote" if job.get("isRemote") else "")
        locations = [job.get("location")] + [
            item.get("location") for item in job.get("secondaryLocations") or []
        ]
        yield {
            "job_id": str(job["id"]), "title": job["title"],
            "location": "; ".join(dict.fromkeys(filter(None, locations))),
            "work_site": site, "employment_type": job.get("employmentType"),
            "apply_link": job.get("jobUrl") or job.get("applyUrl"),
            "posted_date": job.get("publishedAt"), "source": "Ashby",
            "eligibility_text": job.get("descriptionPlain") or "",
        }


def lever(board):
    jobs = read_json(f"https://api.lever.co/v0/postings/{board}", mode="json")
    if not isinstance(jobs, list):
        raise ValueError("Expected Lever postings list")
    for job in jobs:
        categories = job.get("categories") or {}
        location = categories.get("location", "") if isinstance(categories, dict) else ""
        yield {
            "job_id": str(job.get("id") or job.get("hostedUrl")),
            "title": job.get("text"), "location": location,
            "work_site": (job.get("workplaceType") or "").capitalize(),
            "employment_type": categories.get("commitment") if isinstance(categories, dict) else None,
            "apply_link": job.get("hostedUrl"), "posted_date": job.get("createdAt"),
            "eligibility_text": " ".join(filter(None, [
                job.get("descriptionPlain"), job.get("additionalPlain"),
                *(re.sub("<[^>]+>", " ", block.get("content") or "") for block in job.get("lists") or []),
            ])),
            "source": "Lever",
        }


def greenhouse(board, content=False):
    url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
    data = read_json(url, **({"content": "true"} if content else {}))
    for job in data["jobs"]:
        yield {
            "job_id": str(job.get("id") or job.get("absolute_url")),
            "title": job.get("title"), "location": (job.get("location") or {}).get("name", ""),
            "apply_link": job.get("absolute_url"), "posted_date": job.get("updated_at"),
            "eligibility_text": re.sub("<[^>]+>", " ", unescape(job.get("content") or "")),
            "source": "Greenhouse",
        }


def smartrecruiters(board, *, queries=("",), country="", limit=100, max_results=None):
    url = f"https://api.smartrecruiters.com/v1/companies/{board}/postings"
    seen = set()
    for query in queries:
        offset = 0
        while max_results is None or offset < max_results:
            params = {"limit": limit, "offset": offset}
            if query:
                params["q"] = query
            if country:
                params["country"] = country
            data = read_json(url, **params)
            page = data["content"]
            if not page:
                break
            for job in page:
                key = str(job.get("id") or "")
                if not key or key in seen:
                    continue
                seen.add(key)
                loc = job.get("location") or {}
                code = loc.get("country") or country
                yield {
                    "job_id": f"{board.lower()}-{key}", "title": job.get("name"),
                    "location": loc.get("fullLocation") or ", ".join(filter(None, [loc.get("city"), code])),
                    "country": "India" if code.lower() in {"in", "ind", "india"} else code,
                    "work_site": "Remote" if loc.get("remote") else "",
                    "apply_link": f"https://jobs.smartrecruiters.com/{board}/{key}",
                    "source": "SmartRecruiters", "original": job,
                }
            offset += len(page)
            if offset >= data.get("totalFound", offset):
                break


READERS = {"ashby": ashby, "greenhouse": greenhouse, "lever": lever,
           "smartrecruiters": smartrecruiters}


def fetch_board(company, config):
    provider = config["provider"]
    options = dict(config.get("options", {}))
    if provider == "greenhouse" and config.get("geography"):
        options["content"] = True
    for row in READERS[provider](config["board"], **options):
        row["company"] = company
        if provider == "smartrecruiters":
            item = row.pop("original")
            row["source"] = config.get("source", row["source"])
            if config.get("apply_template"):
                row["apply_link"] = config["apply_template"].format(id=item["id"])
            dept = (item.get("department") or {}).get("label")
            if dept:
                row["description"] = f"Department: {dept}"
        if config.get("geography") or provider == "lever":
            row["description"] = row.get("eligibility_text", "")[:300]
        yield row

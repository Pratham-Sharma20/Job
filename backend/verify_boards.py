"""Read-only board smoke test. Run from backend with python verify_boards.py."""
from concurrent.futures import ThreadPoolExecutor
import argparse
import csv
import re
from urllib.parse import urlsplit
from datetime import datetime, timezone
import sys

from adapters.boards import fetch_board
from companies import COMPANIES, STARTUP_BOARDS
from filters import india_eligibility, evaluate_job
from normalizer import normalize_job_dict


def detect_board(url):
    """Parse a public ATS link without making requests to user-supplied hosts."""
    parsed = urlsplit(url)
    hosts = {
        "jobs.ashbyhq.com": "ashby", "jobs.lever.co": "lever",
        "boards.greenhouse.io": "greenhouse", "job-boards.greenhouse.io": "greenhouse",
        "jobs.smartrecruiters.com": "smartrecruiters",
        "careers.smartrecruiters.com": "smartrecruiters",
    }
    board = parsed.path.strip("/").split("/")[0]
    provider = hosts.get(parsed.hostname)
    if not provider or not re.fullmatch(r"[a-zA-Z0-9_.-]+", board) or board in {".", "..", "embed"}:
        raise ValueError("Supply a direct public Ashby, Lever, Greenhouse or SmartRecruiters board URL")
    return provider, board


EARLY_TITLE = re.compile(
    r"\b(interns?|internships?|trainees?|fresher[s]?|apprentice(ship)?|new grad(uate)?|graduate trainee|entry.level)\b",
    re.IGNORECASE,
)


def check_board(name, config=None, links=None):
    cfg = config or COMPANIES[name]
    mode = cfg["geography"]
    eligible, technical, early, early_technical = [], [], [], []
    try:
        rows = list(fetch_board(name, cfg))
        for raw in rows:
            job = normalize_job_dict(raw)
            if not job["title"] or not job["apply_link"].startswith("https://"):
                continue
            if links is not None:
                url = urlsplit(job["apply_link"])
                links.add((url.netloc.lower(), url.path.rstrip("/"), url.query if url.path.endswith("/embed/job_app") else ""))
            args = (job["location"], job["country"], job.get("work_site", ""), raw.get("eligibility_text", ""))
            status, remote = india_eligibility(*args)
            if status != "ELIGIBLE" or (mode == "REMOTE_FROM_INDIA" and not remote):
                continue
            eligible.append(job)
            is_early = EARLY_TITLE.search(job["title"]) or str(job.get("employment_type", "")).lower() in {"intern", "internship"}
            if is_early:
                early.append(job)
            if evaluate_job(job["title"], args[0], args[1], geography_mode=mode,
                            work_site=args[2], description=args[3])["valid"]:
                technical.append(job)
                if is_early:
                    early_technical.append(job)
        sample = (early_technical or early or technical or eligible or [{}])[0]
        return [name, cfg["provider"], cfg["board"], mode, len(rows), len(eligible),
                len(technical), sample.get("title"), sample.get("location"), sample.get("apply_link"),
                len(early), len(early_technical), sample.get("work_site")]
    except Exception as exc:
        return [name, cfg["provider"], cfg["board"], mode, 0, 0, 0, str(exc), "", "", 0, 0, ""]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("names", nargs="*", help="Registered startup names, default all")
    parser.add_argument("--url", help="Check a new direct ATS URL without changing the registry")
    parser.add_argument("--remote-only", action="store_true", help="Require remote India for --url")
    args = parser.parse_args()
    if args.url:
        if len(args.names) != 1:
            parser.error("Provide one company name with --url")
        try:
            provider, board = detect_board(args.url)
        except ValueError as exc:
            parser.error(str(exc))
        mode = "REMOTE_FROM_INDIA" if args.remote_only else "INDIA_OR_REMOTE"
        candidate = dict(provider=provider, board=board, geography=mode)
    elif args.remote_only or any(name not in STARTUP_BOARDS for name in args.names):
        parser.error("Use a registered startup name or supply --url with one new company")
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    sys.stdout.reconfigure(encoding="utf-8")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["company", "provider", "board", "mode", "listed", "eligible", "technical",
                     "example_title", "example_location", "example_url", "early_career", "early_technical", "work_site", "checked_utc"])
    failed = False
    names = args.names or list(STARTUP_BOARDS)
    owners = {}
    board_links = {name: set() for name in names}
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = ([check_board(args.names[0], candidate)] if args.url
                   else pool.map(lambda n: check_board(n, links=board_links[n]), names))
        for result in results:
            for link in board_links[result[0]]:
                owner = owners.setdefault(link, result[0])
                if owner != result[0]:
                    print(f"Shared posting: {owner} and {result[0]} ({link})", file=sys.stderr)
                    failed = True
            writer.writerow([*result, timestamp])
            failed |= not result[5]
    sys.exit(int(failed))

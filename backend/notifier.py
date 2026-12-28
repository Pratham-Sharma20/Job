import os
import html
import time
from collections import defaultdict
from pathlib import Path
from typing import List, Dict, Any, Optional
from urllib.parse import quote_plus
import requests
from dotenv import load_dotenv

from company_domains import (
    COMPANY_DOMAINS,
    get_company_domain,
    parse_csv_env,
    filter_jobs_by_domain_and_company,
)

# Load environment variables
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)
load_dotenv()

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
_MAX_MESSAGE_CHARS = 3800


def _post_telegram_message(
    bot_token: str,
    chat_id: str,
    text: str,
    reply_markup: Optional[Dict[str, Any]] = None,
) -> bool:
    """Dispatches a single HTML message to Telegram with basic 429 retry handling."""
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload: Dict[str, Any] = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup

    for attempt in range(2):
        try:
            response = requests.post(url, json=payload, timeout=15)
            if response.status_code == 200:
                return response.json().get("ok") is True
            if response.status_code == 429 and attempt == 0:
                retry_after = 2
                try:
                    retry_after = int(response.json().get("parameters", {}).get("retry_after", 2))
                except Exception:
                    pass
                time.sleep(min(retry_after, 10))
                continue
            print(f"Failed to send Telegram notification (status {response.status_code})")
            return False
        except Exception as e:
            print(f"Error dispatching Telegram alert: {type(e).__name__}")
            return False
    return False


def send_telegram_notification(job: Dict[str, Any]) -> None:
    """Sends a Telegram notification message about a single newly scraped job."""
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN") or TELEGRAM_BOT_TOKEN
    chat_id = os.environ.get("TELEGRAM_CHAT_ID") or TELEGRAM_CHAT_ID

    if not bot_token or not chat_id:
        print("Telegram notifications skipped: TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is not configured in .env.")
        return

    company = job.get("company", "Unknown Company")
    title = job.get("title", "Unknown Title")
    location = job.get("location", "Unknown Location")
    apply_link = job.get("apply_link", "") or job.get("link", "")

    c_esc = html.escape(str(company))
    t_esc = html.escape(str(title))
    l_esc = html.escape(str(location))

    message = (
        f"🚨 <b>New Job Added!</b>\n\n"
        f"🏢 <b>Company:</b> {c_esc}\n"
        f"💼 <b>Role:</b> {t_esc}\n"
        f"📍 <b>Location:</b> {l_esc}\n"
    )

    if apply_link:
        link_esc = html.escape(str(apply_link), quote=True)
        message += f'🔗 <b>Apply:</b> <a href="{link_esc}">Click Here to Apply</a>\n'

    if _post_telegram_message(bot_token, chat_id, message):
        print(f"Telegram notification sent successfully for {title} @ {company}.")


def _format_company_block(company: str, company_jobs: List[Dict[str, Any]]) -> str:
    """Formats a single company's jobs inside a collapsible Telegram blockquote."""
    c_esc = html.escape(company)
    lines = []
    for job in company_jobs:
        title = html.escape(str(job.get("title") or "Unknown Role"))
        location = html.escape(str(job.get("location") or "India"))
        apply_link = str(job.get("apply_link") or job.get("link") or "").strip()
        if apply_link:
            link_esc = html.escape(apply_link, quote=True)
            lines.append(f'• <a href="{link_esc}">{title}</a> — {location}')
        else:
            lines.append(f"• {title} — {location}")

    inner = "\n".join(lines)
    return f"\n🏢 <b>{c_esc}</b> ({len(company_jobs)} new)\n<blockquote expandable>{inner}</blockquote>"


def _build_company_keyboard(
    companies_in_chunk: List[tuple],
    frontend_url: str,
) -> Optional[Dict[str, Any]]:
    """Builds a 2-column inline keyboard of company-specific quick-filter links."""
    base = (frontend_url or "").strip().rstrip("/")
    if not base.startswith(("https://", "http://")):
        return None

    rows = []
    current_row = []
    for company, count in companies_in_chunk:
        current_row.append({
            "text": f"🏢 {company} ({count})",
            "url": f"{base}/?company={quote_plus(company)}",
        })
        if len(current_row) == 2:
            rows.append(current_row)
            current_row = []
    if current_row:
        rows.append(current_row)

    return {"inline_keyboard": rows} if rows else None


def build_domain_digest_messages(
    jobs: List[Dict[str, Any]],
    allowed_domains: Optional[List[str]] = None,
    allowed_companies: Optional[List[str]] = None,
    excluded_companies: Optional[List[str]] = None,
    frontend_url: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Groups jobs by company domain, applies optional secondary company filters,
    and returns chunked Telegram message payloads with expandable per-company blocks.
    """
    if allowed_domains is None:
        allowed_domains = parse_csv_env(os.environ.get("TELEGRAM_FILTER_DOMAINS"))
    if allowed_companies is None:
        allowed_companies = parse_csv_env(os.environ.get("TELEGRAM_FILTER_COMPANIES"))
    if excluded_companies is None:
        excluded_companies = parse_csv_env(os.environ.get("TELEGRAM_EXCLUDE_COMPANIES"))
    if frontend_url is None:
        frontend_url = os.environ.get("FRONTEND_URL", "")

    filtered = filter_jobs_by_domain_and_company(
        jobs,
        allowed_domains=allowed_domains,
        allowed_companies=allowed_companies,
        excluded_companies=excluded_companies,
    )
    if not filtered:
        return []

    by_domain: Dict[str, Dict[str, List[Dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for job in filtered:
        company = str(job.get("company") or "Unknown Company").strip()
        domain = str(job.get("domain") or get_company_domain(company)).strip()
        by_domain[domain][company].append(job)

    ordered_domains = [d for d in COMPANY_DOMAINS.keys() if d in by_domain]
    for d in sorted(by_domain.keys()):
        if d not in ordered_domains:
            ordered_domains.append(d)

    messages: List[Dict[str, Any]] = []
    for domain in ordered_domains:
        company_map = by_domain[domain]
        sorted_companies = sorted(company_map.keys(), key=str.lower)
        total_domain_jobs = sum(len(company_map[c]) for c in sorted_companies)

        header = (
            f"📂 <b>{html.escape(domain)}</b>\n"
            f"<i>{total_domain_jobs} new jobs across {len(sorted_companies)} companies</i>"
        )
        current_text = header
        chunk_companies: List[tuple] = []

        for company in sorted_companies:
            remaining = company_map[company]
            position = 0
            while position < len(remaining):
                # Fit whole HTML blocks, even when one company spans many messages.
                count = 0
                block = ""
                while position + count < len(remaining):
                    candidate = _format_company_block(company, remaining[position:position + count + 1])
                    if len(current_text) + len(candidate) > _MAX_MESSAGE_CHARS:
                        break
                    count += 1
                    block = candidate
                if not count and not chunk_companies:
                    # An exceptionally long URL or title must not poison the entire digest.
                    job = remaining[position]
                    compact = {k: str(job.get(k) or "")[:160] for k in ("title", "location")}
                    block = _format_company_block(company[:100], [compact])
                    count = 1
                if count:
                    current_text += block
                    chunk_companies.append((company, count))
                    position += count
                if position < len(remaining):
                    messages.append({
                        "domain": domain, "text": current_text,
                        "reply_markup": _build_company_keyboard(chunk_companies, frontend_url),
                    })
                    current_text = f"📂 <b>{html.escape(domain)} (cont.)</b>"
                    chunk_companies = []

        if chunk_companies:
            messages.append({
                "domain": domain,
                "text": current_text,
                "reply_markup": _build_company_keyboard(chunk_companies, frontend_url),
            })

    return messages


def send_grouped_telegram_digest(
    jobs: List[Dict[str, Any]],
    allowed_domains: Optional[List[str]] = None,
    allowed_companies: Optional[List[str]] = None,
    excluded_companies: Optional[List[str]] = None,
    frontend_url: Optional[str] = None,
) -> int:
    """
    Sends domain-grouped Telegram digest messages (with collapsible per-company
    sections and optional secondary company filtering). Returns count of messages sent.
    """
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN") or TELEGRAM_BOT_TOKEN
    chat_id = os.environ.get("TELEGRAM_CHAT_ID") or TELEGRAM_CHAT_ID

    if not bot_token or not chat_id:
        print("Telegram digest skipped: TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is not configured in .env.")
        return 0

    payloads = build_domain_digest_messages(
        jobs,
        allowed_domains=allowed_domains,
        allowed_companies=allowed_companies,
        excluded_companies=excluded_companies,
        frontend_url=frontend_url,
    )
    if not payloads:
        print("Telegram digest: no new matching jobs to notify.")
        return 0

    sent_count = 0
    for idx, msg in enumerate(payloads):
        if _post_telegram_message(bot_token, chat_id, msg["text"], msg.get("reply_markup")):
            sent_count += 1
        if idx < len(payloads) - 1:
            time.sleep(0.5)

    print(f"Telegram domain digest dispatched: {sent_count}/{len(payloads)} messages sent.")
    return sent_count

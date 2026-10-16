import os
import html
from pathlib import Path
import requests
from dotenv import load_dotenv

# Load environment variables
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)
load_dotenv()

TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

def send_telegram_notification(job):
    """Sends a Telegram notification message about a newly scraped job."""
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN") or TELEGRAM_BOT_TOKEN
    chat_id = os.environ.get("TELEGRAM_CHAT_ID") or TELEGRAM_CHAT_ID

    if not bot_token or not chat_id:
        print("Telegram notifications skipped: TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID is not configured in .env.")
        return

    company = job.get("company", "Unknown Company")
    title = job.get("title", "Unknown Title")
    location = job.get("location", "Unknown Location")
    apply_link = job.get("apply_link", "") or job.get("link", "")

    # Escape HTML to prevent formatting syntax errors on special characters (e.g. &, <, >)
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
        message += f"🔗 <b>Apply:</b> <a href=\"{apply_link}\">Click Here to Apply</a>\n"

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML",
        "disable_web_page_preview": False
    }

    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code != 200:
            print(f"Failed to send Telegram notification (status {response.status_code}): {response.text}")
        else:
            print(f"Telegram notification sent successfully for {title} @ {company}.")
    except Exception as e:
        print(f"Error dispatching Telegram alert: {e}")

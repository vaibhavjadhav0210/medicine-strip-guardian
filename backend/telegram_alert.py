"""Optional Telegram family alert for missed doses (OFF by default)."""

import httpx

from backend.config import TELEGRAM_ALERTS_ENABLED, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID


async def send_missed_dose_alert(medicine_name: str, scheduled_time: str) -> dict:
    """Send a Telegram message if TELEGRAM_ALERTS_ENABLED=true and credentials exist."""
    if not TELEGRAM_ALERTS_ENABLED:
        return {"sent": False, "reason": "Telegram alerts are disabled (default)."}

    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return {"sent": False, "reason": "Telegram bot token or chat ID is missing in .env."}

    text = (
        f"Medicine Strip Guardian Alert:\n"
        f"A scheduled dose of '{medicine_name}' at {scheduled_time} was marked MISSED.\n"
        f"Please check in with your family member."
    )
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            resp = await client.post(url, json={"chat_id": TELEGRAM_CHAT_ID, "text": text})
            if resp.status_code == 200:
                return {"sent": True}
            return {"sent": False, "reason": f"Telegram API returned {resp.status_code}"}
    except Exception as exc:
        return {"sent": False, "reason": str(exc)}

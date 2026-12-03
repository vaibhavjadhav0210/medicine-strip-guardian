"""Expiry date parser and status checker.
Supports common Indian medicine strip formats like:
  08/2027, 08/27, AUG 2027, AUG-27, 2027-08, EXP 12/2026
"""

import calendar
import re
from datetime import date, timedelta
from typing import Optional

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}


def parse_expiry_date(raw_expiry: Optional[str]) -> Optional[date]:
    """Parse an expiry string into the last day of that expiry month."""
    if not raw_expiry or not isinstance(raw_expiry, str):
        return None

    text = raw_expiry.strip().lower()
    # Remove common prefixes
    text = re.sub(r"\b(exp|expiry|use before|best before|valid till)\b[:.\-\s]*", "", text)
    text = text.strip()
    if not text:
        return None

    # Pattern 1: YYYY-MM or YYYY/MM or YYYY-MM-DD
    m = re.search(r"\b(20\d{2})[-/](\d{1,2})(?:[-/](\d{1,2}))?\b", text)
    if m:
        year, month = int(m.group(1)), int(m.group(2))
        if 1 <= month <= 12:
            day = int(m.group(3)) if m.group(3) else calendar.monthrange(year, month)[1]
            day = min(day, calendar.monthrange(year, month)[1])
            return date(year, month, day)

    # Pattern 2: MM/YYYY or MM-YYYY or MM/YY or MM-YY
    m = re.search(r"\b(\d{1,2})[-/](\d{2,4})\b", text)
    if m:
        month = int(m.group(1))
        year_raw = int(m.group(2))
        year = 2000 + year_raw if year_raw < 100 else year_raw
        if 1 <= month <= 12 and 2000 <= year <= 2099:
            last_day = calendar.monthrange(year, month)[1]
            return date(year, month, last_day)

    # Pattern 3: MonthName YYYY or MonthName YY (e.g. AUG 2027, SEP-26)
    m = re.search(r"\b([a-z]{3,9})[\s\-/.,]*(\d{2,4})\b", text)
    if m:
        mon_str = m.group(1)
        year_raw = int(m.group(2))
        year = 2000 + year_raw if year_raw < 100 else year_raw
        if mon_str in MONTH_MAP and 2000 <= year <= 2099:
            month = MONTH_MAP[mon_str]
            last_day = calendar.monthrange(year, month)[1]
            return date(year, month, last_day)

    return None


def check_expiry_status(
    raw_expiry: Optional[str],
    today: Optional[date] = None,
    soon_days: int = 60,
) -> dict:
    """Return expiry status: 'valid' (green), 'expiring_soon' (yellow),
    'expired' (red), or 'unknown' (gray).
    """
    ref_today = today or date.today()
    parsed = parse_expiry_date(raw_expiry)

    if parsed is None:
        return {
            "raw_expiry": raw_expiry or "",
            "parsed_date": None,
            "status": "unknown",
            "color": "gray",
            "label_en": "Expiry date not clear on strip — please check the printed EXP date carefully.",
            "label_hi": "स्ट्रिप पर एक्सपायरी तारीख साफ नहीं दिख रही — कृपया छपी हुई EXP तारीख ध्यान से जांचें।",
        }

    if parsed < ref_today:
        return {
            "raw_expiry": raw_expiry or "",
            "parsed_date": parsed.isoformat(),
            "status": "expired",
            "color": "red",
            "label_en": f"EXPIRED ({parsed.strftime('%b %Y')}). Do NOT take this medicine.",
            "label_hi": f"एक्सपायर हो चुकी है ({parsed.strftime('%b %Y')})। यह दवा बिल्कुल न लें।",
        }

    if parsed <= ref_today + timedelta(days=soon_days):
        days_left = (parsed - ref_today).days
        return {
            "raw_expiry": raw_expiry or "",
            "parsed_date": parsed.isoformat(),
            "status": "expiring_soon",
            "color": "yellow",
            "label_en": f"Expiring soon ({parsed.strftime('%b %Y')}, {days_left} days left).",
            "label_hi": f"जल्द एक्सपायर होने वाली है ({parsed.strftime('%b %Y')}, {days_left} दिन बाकी)।",
        }

    return {
        "raw_expiry": raw_expiry or "",
        "parsed_date": parsed.isoformat(),
        "status": "valid",
        "color": "green",
        "label_en": f"Valid (until {parsed.strftime('%b %Y')}).",
        "label_hi": f"वैध / सुरक्षित ({parsed.strftime('%b %Y')} तक)।",
    }

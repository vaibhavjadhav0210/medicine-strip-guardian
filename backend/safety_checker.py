"""Safety Checker for Medicine Strip Guardian.
Compares AI-rewritten explanation text against the SQLite knowledge base row
and blocks any answer that introduces unverified numbers, doses, or unsafe claims.
"""

import re
from typing import Any

from backend.config import MANDATORY_DISCLAIMER_EN, MANDATORY_DISCLAIMER_HI

UNIT_NUMBER_PATTERN = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|iu|tablet|tablets|capsule|capsules|tab|tabs|cap|caps|hr|hrs|hour|hours|times|day|days)\b",
    re.IGNORECASE,
)


def _extract_unit_numbers(text: str) -> set[tuple[str, str]]:
    """Extract (number, unit_stem) pairs from text for comparison."""
    pairs = set()
    for num, unit in UNIT_NUMBER_PATTERN.findall(text or ""):
        u = unit.lower().rstrip("s")
        pairs.add((num, u))
    return pairs


def _extract_all_numbers(text: str) -> set[str]:
    return set(re.findall(r"\b\d+(?:\.\d+)?\b", text or ""))


def build_db_only_summary(
    db_row: dict[str, Any],
    language: str = "en",
    expiry_info: dict[str, Any] | None = None,
) -> str:
    """Build a 100% deterministic explanation strictly from database fields."""
    is_hi = language.lower().startswith("hi")
    expiry_label = ""
    if expiry_info:
        expiry_label = expiry_info.get("label_hi" if is_hi else "label_en", "")

    if is_hi:
        parts = [
            f"दवा का नाम: {db_row.get('brand_examples', '')} ({db_row.get('salt', '')} {db_row.get('strength', '')}).",
            f"उपयोग: {db_row.get('purpose_hi') or db_row.get('purpose_en') or 'जानकारी उपलब्ध नहीं'}.",
            f"मात्रा (डोज़): {db_row.get('dose_text') or 'डॉक्टर से पूछें'}.",
            f"कब लें: {db_row.get('timing') or 'डॉक्टर की सलाह अनुसार'} | भोजन: {db_row.get('food_instruction') or 'निर्देश देखें'}.",
            f"उम्र सावधानी: बच्चे: {db_row.get('age_child') or 'डॉक्टर से पूछें'} | वयस्क: {db_row.get('age_adult') or 'डॉक्टर से पूछें'} | बुजुर्ग: {db_row.get('age_elder') or 'डॉक्टर से पूछें'}.",
            f"मुख्य चेतावनी: {db_row.get('warnings') or 'सावधानी बरतें'}.",
        ]
        if expiry_label:
            parts.append(f"एक्सपायरी: {expiry_label}")
        parts.append(f"{MANDATORY_DISCLAIMER_EN} / {MANDATORY_DISCLAIMER_HI}")
        return "\n".join(parts)

    parts = [
        f"Medicine: {db_row.get('brand_examples', '')} ({db_row.get('salt', '')} {db_row.get('strength', '')}).",
        f"Purpose: {db_row.get('purpose_en') or 'Not available'}.",
        f"Usual Dose: {db_row.get('dose_text') or 'Ask your doctor'}.",
        f"When to take: {db_row.get('timing') or 'As advised'} | Food: {db_row.get('food_instruction') or 'Check label'}.",
        f"Age groups: Child: {db_row.get('age_child') or 'Ask doctor'} | Adult: {db_row.get('age_adult') or 'Ask doctor'} | Elder: {db_row.get('age_elder') or 'Ask doctor'}.",
        f"Warnings: {db_row.get('warnings') or 'Use with caution'}.",
    ]
    if expiry_label:
        parts.append(f"Expiry: {expiry_label}")
    parts.append(f"{MANDATORY_DISCLAIMER_EN} / {MANDATORY_DISCLAIMER_HI}")
    return "\n".join(parts)


def check_safety(
    ai_text: str,
    db_row: dict[str, Any],
    language: str = "en",
    expiry_info: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare AI-rewritten text with database values.
    Blocks the AI text if any dose/strength/unit number or safety rule differs.
    """
    reasons: list[str] = []

    if not ai_text or not ai_text.strip():
        reasons.append("Empty AI explanation.")

    # Combine all allowed source text from the DB row + expiry info
    allowed_source = " ".join(
        str(db_row.get(k, ""))
        for k in (
            "brand_examples",
            "salt",
            "strength",
            "purpose_en",
            "purpose_hi",
            "age_child",
            "age_adult",
            "age_elder",
            "dose_text",
            "timing",
            "food_instruction",
            "warnings",
        )
    )
    if expiry_info:
        allowed_source += " " + str(expiry_info.get("label_en", "")) + " " + str(expiry_info.get("label_hi", ""))

    # 1. Check unit+number pairs (e.g., "650 mg", "2 tablets", "8 hours")
    ai_unit_nums = _extract_unit_numbers(ai_text)
    db_unit_nums = _extract_unit_numbers(allowed_source)
    db_all_nums = _extract_all_numbers(allowed_source)

    for num, unit in ai_unit_nums:
        # Allow if exact (num, unit) is in DB or if the number itself is in DB (handles Hindi/English unit translation)
        if (num, unit) not in db_unit_nums and num not in db_all_nums:
            reasons.append(f"Unverified number/unit '{num} {unit}' not found in database row.")

    # 2. Check prescription-only consistency
    rx_only = str(db_row.get("prescription_only", "no")).strip().lower() == "yes"
    lower_ai = ai_text.lower()
    if rx_only and ("no prescription needed" in lower_ai or "over-the-counter" in lower_ai):
        reasons.append("AI claimed no prescription needed for a prescription-only medicine.")

    # 3. Check child safety consistency
    child_rule = str(db_row.get("age_child", "")).strip().lower()
    if (child_rule.startswith("no") or "ask doctor" in child_rule) and (
        "safe for all children" in lower_ai or "give freely to children" in lower_ai
    ):
        reasons.append("AI contradicted child age restriction in database.")

    blocked = len(reasons) > 0
    if blocked:
        safe_text = build_db_only_summary(db_row, language=language, expiry_info=expiry_info)
    else:
        safe_text = ai_text.strip()
        if MANDATORY_DISCLAIMER_EN.lower() not in safe_text.lower():
            safe_text += f"\n\n{MANDATORY_DISCLAIMER_EN} / {MANDATORY_DISCLAIMER_HI}"

    return {
        "blocked": blocked,
        "reasons": reasons,
        "final_text": safe_text,
    }


def build_extra_warnings(db_row: dict[str, Any], language: str = "en") -> list[dict[str, str]]:
    """Generate structured extra warnings for children, pregnancy, elders, and Rx."""
    is_hi = language.lower().startswith("hi")
    badges: list[dict[str, str]] = []

    rx_only = str(db_row.get("prescription_only", "no")).strip().lower() == "yes"
    if rx_only:
        badges.append({
            "type": "prescription",
            "title": "डॉक्टर की पर्ची ज़रूरी (Prescription Only)" if is_hi else "Prescription-Only Medicine",
            "text": "यह दवा बिना डॉक्टर की सलाह और पर्ची के न लें।" if is_hi else "Take only as prescribed by a qualified doctor.",
        })

    child = str(db_row.get("age_child", "")).strip()
    if child:
        badges.append({
            "type": "child",
            "title": "बच्चों के लिए सावधानी" if is_hi else "Children Warning",
            "text": child,
        })

    elder = str(db_row.get("age_elder", "")).strip()
    if elder:
        badges.append({
            "type": "elder",
            "title": "बुजुर्गों के लिए सावधानी" if is_hi else "Elders Warning",
            "text": elder,
        })

    warnings_text = str(db_row.get("warnings", "")).lower()
    if "pregnan" in warnings_text:
        badges.append({
            "type": "pregnancy",
            "title": "गर्भावस्था चेतावनी" if is_hi else "Pregnancy Warning",
            "text": "गर्भावस्था में लेने से पहले डॉक्टर से जरूर पूछें।" if is_hi else "Check pregnancy warning carefully and consult your doctor before use.",
        })

    if str(db_row.get("verified", "no")).strip().lower() != "yes":
        badges.append({
            "type": "unverified",
            "title": "फार्मासिस्ट समीक्षा लंबित" if is_hi else "Pending Pharmacist Review",
            "text": "यह डेटाबेस प्रविष्टि अभी 'verified=no' है; कृपया फार्मासिस्ट से पुष्टि करें।" if is_hi else "This knowledge base row is marked verified=no; please confirm details with a pharmacist.",
        })

    return badges

"""AI Pipeline for Medicine Strip Guardian.
Flow:
  photo -> Gemini Vision extracts JSON {name, salt, strength, expiry, batch, confidence}
  (fallback to Tesseract OCR if Gemini fails/quota ends/key missing)
  -> match salt/brand in SQLite (fuzzy match)
  -> if found, build answer from DB fields only
  -> Gemini ONLY rewrites it in simple Hindi or English (no new medical facts)
  -> safety_checker compares final text with DB values and blocks if anything differs.
"""

import io
import json
import re
from typing import Any, Optional

from PIL import Image

from backend.config import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    MANDATORY_DISCLAIMER_EN,
    MANDATORY_DISCLAIMER_HI,
    MIN_CONFIDENCE_THRESHOLD,
    MIN_MATCH_SCORE_THRESHOLD,
)
from backend.db import fuzzy_match_medicine
from backend.expiry import check_expiry_status
from backend.safety_checker import build_db_only_summary, build_extra_warnings, check_safety

try:
    from google import genai
    from google.genai import types
except ImportError:  # pragma: no cover
    genai = None
    types = None

try:
    import pytesseract
except ImportError:  # pragma: no cover
    pytesseract = None


DEFAULT_EXTRACTED = {
    "name": "",
    "salt": "",
    "strength": "",
    "expiry": "",
    "batch": "",
    "confidence": 0.0,
}


def parse_strip_json(raw_text: str) -> dict[str, Any]:
    """Parse Gemini's JSON output safely, handling markdown fences and missing fields."""
    if not raw_text or not isinstance(raw_text, str):
        return dict(DEFAULT_EXTRACTED)

    cleaned = raw_text.strip()
    # Strip markdown code fences if present
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)

    # Extract first JSON object if extra text surrounds it
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        return dict(DEFAULT_EXTRACTED)

    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return dict(DEFAULT_EXTRACTED)

    if not isinstance(data, dict):
        return dict(DEFAULT_EXTRACTED)

    try:
        conf = float(data.get("confidence", 0.0) or 0.0)
    except (TypeError, ValueError):
        conf = 0.0
    conf = max(0.0, min(1.0, conf))

    return {
        "name": str(data.get("name") or "").strip(),
        "salt": str(data.get("salt") or "").strip(),
        "strength": str(data.get("strength") or "").strip(),
        "expiry": str(data.get("expiry") or "").strip(),
        "batch": str(data.get("batch") or "").strip(),
        "confidence": round(conf, 3),
    }


def tesseract_fallback_extract(image_bytes: bytes) -> dict[str, Any]:
    """Free local OCR fallback using Tesseract when Gemini is unavailable."""
    if pytesseract is None:
        return {
            **DEFAULT_EXTRACTED,
            "raw_ocr_text": "",
            "fallback_message_en": "AI vision is unavailable and pytesseract is not installed. Please enter the medicine name manually or try again.",
            "fallback_message_hi": "AI विज़न उपलब्ध नहीं है और Tesseract OCR इंस्टॉल नहीं है। कृपया दवा का नाम लिखकर खोजें।",
        }

    try:
        img = Image.open(io.BytesIO(image_bytes))
        ocr_text = pytesseract.image_to_string(img)
    except Exception as exc:
        return {
            **DEFAULT_EXTRACTED,
            "raw_ocr_text": "",
            "fallback_message_en": f"AI vision is unavailable and Tesseract OCR could not run ({exc}). Please type the medicine name or use a clearer photo.",
            "fallback_message_hi": "AI विज़न उपलब्ध नहीं है और Tesseract OCR चल नहीं सका। कृपया दवा का नाम टाइप करें या साफ फोटो लें।",
        }

    lines = [ln.strip() for ln in ocr_text.splitlines() if ln.strip()]
    strength_match = re.search(r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|ml|iu|g)\b", ocr_text, re.IGNORECASE)
    expiry_match = re.search(
        r"(?:exp|expiry)?[:.\s]*((?:0?[1-9]|1[0-2])[-/](?:20)?\d{2}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[\s\-/]*(?:20)?\d{2})",
        ocr_text,
        re.IGNORECASE,
    )
    batch_match = re.search(r"\b(?:b\.?\s*no|batch)[:.\s]*([A-Z0-9\-]{3,15})", ocr_text, re.IGNORECASE)

    # Heuristic: first meaningful line >= 3 chars as candidate name/salt
    candidate_name = ""
    for ln in lines:
        if len(ln) >= 3 and not re.match(r"^(exp|mfg|batch|b\.no|mrp)", ln, re.IGNORECASE):
            candidate_name = ln[:60]
            break

    conf = 0.45 if candidate_name else 0.15
    if strength_match and candidate_name:
        conf = 0.60

    return {
        "name": candidate_name,
        "salt": candidate_name,
        "strength": strength_match.group(0) if strength_match else "",
        "expiry": expiry_match.group(1) if expiry_match else "",
        "batch": batch_match.group(1) if batch_match else "",
        "confidence": conf,
        "raw_ocr_text": ocr_text[:500],
        "fallback_message_en": "Gemini AI was unavailable, so we used free local Tesseract OCR. Please double-check the detected name.",
        "fallback_message_hi": "Gemini AI उपलब्ध नहीं था, इसलिए हमने मुफ्त लोकल Tesseract OCR का उपयोग किया। कृपया नाम की जांच करें।",
    }


def _get_gemini_client() -> Optional[Any]:
    if not GEMINI_API_KEY or GEMINI_API_KEY == "your_gemini_api_key_here" or genai is None:
        return None
    try:
        return genai.Client(api_key=GEMINI_API_KEY)
    except Exception:
        return None


def extract_strip_with_gemini(image_bytes: bytes, mime_type: str = "image/jpeg") -> tuple[dict[str, Any], bool, str]:
    """Extract strip JSON using Gemini Vision, falling back to Tesseract OCR on error.
    Returns (extracted_dict, fallback_used, notice_message).
    """
    client = _get_gemini_client()
    if client is None or types is None:
        fb = tesseract_fallback_extract(image_bytes)
        return fb, True, fb.get("fallback_message_en", "Using local OCR fallback.")

    prompt = (
        "You are reading a photo of a medicine strip (blister pack or label). "
        "Extract ONLY what is visibly printed on the strip. Do NOT guess or invent missing values. "
        "Return ONLY valid JSON with these exact keys:\n"
        '{"name": "", "salt": "", "strength": "", "expiry": "", "batch": "", "confidence": 0.0}\n'
        "Rules:\n"
        "- name: brand or product name printed on strip (or empty string if unreadable)\n"
        "- salt: generic active ingredient/composition printed on strip (or empty string)\n"
        "- strength: e.g. '650 mg' or '500 mg + 125 mg' (or empty string)\n"
        "- expiry: printed expiry date string e.g. '08/2027' or 'AUG 2026' (or empty string)\n"
        "- batch: batch number if visible (or empty string)\n"
        "- confidence: float between 0.0 and 1.0 reflecting how clear and readable the text is.\n"
    )

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type or "image/jpeg"),
                prompt,
            ],
        )
        parsed = parse_strip_json(response.text or "")
        return parsed, False, ""
    except Exception as exc:
        fb = tesseract_fallback_extract(image_bytes)
        fb["gemini_error"] = str(exc)
        return fb, True, fb.get("fallback_message_en", "Gemini unavailable; used local OCR fallback.")


def rewrite_db_facts_with_gemini(
    db_row: dict[str, Any],
    language: str = "en",
    expiry_info: Optional[dict[str, Any]] = None,
) -> tuple[str, bool]:
    """Ask Gemini ONLY to rewrite verified database fields in simple elder-friendly Hindi or English.
    Returns (rewritten_text, used_gemini).
    """
    client = _get_gemini_client()
    if client is None:
        return build_db_only_summary(db_row, language=language, expiry_info=expiry_info), False

    target_lang = "simple, respectful Hindi (Devanagari)" if language.lower().startswith("hi") else "simple, clear English"
    facts = {
        "brand_examples": db_row.get("brand_examples", ""),
        "salt": db_row.get("salt", ""),
        "strength": db_row.get("strength", ""),
        "purpose": db_row.get("purpose_hi" if language.lower().startswith("hi") else "purpose_en", ""),
        "age_child": db_row.get("age_child", ""),
        "age_adult": db_row.get("age_adult", ""),
        "age_elder": db_row.get("age_elder", ""),
        "dose_text": db_row.get("dose_text", ""),
        "timing": db_row.get("timing", ""),
        "food_instruction": db_row.get("food_instruction", ""),
        "warnings": db_row.get("warnings", ""),
        "prescription_only": db_row.get("prescription_only", "no"),
        "expiry_status": (expiry_info or {}).get("label_hi" if language.lower().startswith("hi") else "label_en", ""),
    }

    prompt = (
        f"Rewrite ONLY the following verified medicine facts into {target_lang} for an elderly person.\n"
        "STRICT RULES:\n"
        "1. Do NOT add any new medical facts, doses, numbers, diseases, or advice.\n"
        "2. Keep every number, unit (mg, mcg, hours, tablets), and age restriction identical to the input.\n"
        "3. Keep it short, warm, and easy to read in 5-6 bullet points.\n"
        f"4. End with: {MANDATORY_DISCLAIMER_EN} / {MANDATORY_DISCLAIMER_HI}\n\n"
        f"FACTS JSON:\n{json.dumps(facts, ensure_ascii=False, indent=2)}"
    )

    try:
        response = client.models.generate_content(model=GEMINI_MODEL, contents=prompt)
        text = (response.text or "").strip()
        if text:
            return text, True
    except Exception:
        pass

    return build_db_only_summary(db_row, language=language, expiry_info=expiry_info), False


def analyze_strip_image(
    image_bytes: bytes,
    mime_type: str = "image/jpeg",
    language: str = "en",
) -> dict[str, Any]:
    """Full end-to-end pipeline: photo -> extract -> SQLite match -> DB rewrite -> safety check."""
    extracted, fallback_used, fallback_notice = extract_strip_with_gemini(image_bytes, mime_type=mime_type)
    expiry_info = check_expiry_status(extracted.get("expiry", ""))

    return _build_result_from_extracted(
        extracted=extracted,
        expiry_info=expiry_info,
        language=language,
        fallback_used=fallback_used,
        fallback_notice=fallback_notice,
    )


def analyze_manual_query(
    name: str = "",
    salt: str = "",
    strength: str = "",
    expiry: str = "",
    language: str = "en",
) -> dict[str, Any]:
    """Allow manual lookup (or fallback correction) through the same DB + safety pipeline."""
    extracted = {
        "name": name.strip(),
        "salt": salt.strip(),
        "strength": strength.strip(),
        "expiry": expiry.strip(),
        "batch": "",
        "confidence": 1.0 if (name.strip() or salt.strip()) else 0.0,
    }
    expiry_info = check_expiry_status(expiry)
    return _build_result_from_extracted(
        extracted=extracted,
        expiry_info=expiry_info,
        language=language,
        fallback_used=False,
        fallback_notice="",
    )


def _build_result_from_extracted(
    extracted: dict[str, Any],
    expiry_info: dict[str, Any],
    language: str,
    fallback_used: bool,
    fallback_notice: str,
) -> dict[str, Any]:
    confidence = float(extracted.get("confidence", 0.0) or 0.0)
    db_row, match_score = fuzzy_match_medicine(
        name=extracted.get("name", ""),
        salt=extracted.get("salt", ""),
        strength=extracted.get("strength", ""),
    )

    is_hi = language.lower().startswith("hi")

    # Safety Rule 3: If unreadable, not in KB, or confidence is low -> "I am not sure"
    not_sure = (
        db_row is None
        or confidence < MIN_CONFIDENCE_THRESHOLD
        or match_score < MIN_MATCH_SCORE_THRESHOLD
    )

    if not_sure:
        not_sure_en = (
            "I am not sure. The strip text is unclear, confidence is low, or this medicine is not in our local knowledge base. "
            "Please take a clearer, well-lit photo or ask your doctor or pharmacist."
        )
        not_sure_hi = (
            "मुझे पूरा यकीन नहीं है। स्ट्रिप का टेक्स्ट साफ नहीं है, या यह दवा हमारे लोकल डेटाबेस में नहीं है। "
            "कृपया रोशनी में साफ फोटो लें या अपने डॉक्टर / फार्मासिस्ट से पूछें।"
        )
        return {
            "status": "not_sure",
            "extracted": extracted,
            "match_score": match_score,
            "expiry": expiry_info,
            "fallback_used": fallback_used,
            "fallback_notice": fallback_notice,
            "medicine": None,
            "explanation": not_sure_hi if is_hi else not_sure_en,
            "disclaimer_en": MANDATORY_DISCLAIMER_EN,
            "disclaimer_hi": MANDATORY_DISCLAIMER_HI,
            "safety_check": {"blocked": False, "reasons": []},
            "extra_warnings": [],
            "why_source": None,
        }

    # Matched in DB: rewrite ONLY DB fields
    rewritten_text, used_gemini_rewrite = rewrite_db_facts_with_gemini(
        db_row=db_row,
        language=language,
        expiry_info=expiry_info,
    )

    safety = check_safety(
        ai_text=rewritten_text,
        db_row=db_row,
        language=language,
        expiry_info=expiry_info,
    )

    return {
        "status": "ok",
        "extracted": extracted,
        "match_score": match_score,
        "expiry": expiry_info,
        "fallback_used": fallback_used,
        "fallback_notice": fallback_notice,
        "used_gemini_rewrite": used_gemini_rewrite,
        "medicine": db_row,
        "explanation": safety["final_text"],
        "disclaimer_en": MANDATORY_DISCLAIMER_EN,
        "disclaimer_hi": MANDATORY_DISCLAIMER_HI,
        "safety_check": {
            "blocked": safety["blocked"],
            "reasons": safety["reasons"],
        },
        "extra_warnings": build_extra_warnings(db_row, language=language),
        "why_source": {
            "matched_id": db_row.get("id"),
            "brand_examples": db_row.get("brand_examples"),
            "salt": db_row.get("salt"),
            "strength": db_row.get("strength"),
            "source_name": db_row.get("source_name"),
            "source_url": db_row.get("source_url"),
            "verified": db_row.get("verified"),
        },
    }

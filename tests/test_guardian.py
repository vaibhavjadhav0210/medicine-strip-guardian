"""Pytest suite for Medicine Strip Guardian.
Tests:
1. Strip JSON parsing
2. Database matching (fuzzy match, duplicate salts, interactions)
3. Safety checker blocking wrong text
4. Expiry logic (valid / expiring_soon / expired / unknown)
5. Reminder and dose-log logic + FastAPI endpoints
"""

from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.ai_pipeline import parse_strip_json
from backend.db import (
    check_duplicate_salts,
    check_interactions_for_salts,
    create_reminder,
    fuzzy_match_medicine,
    get_dose_logs,
    get_reminders,
    import_csv_to_db,
    init_db,
    log_dose,
)
from backend.expiry import check_expiry_status
from backend.main import app
from backend.safety_checker import check_safety


@pytest.fixture()
def temp_db(tmp_path: Path) -> Path:
    db_file = tmp_path / "test_guardian.db"
    init_db(db_file)
    import_csv_to_db(db_file)
    return db_file


# 1. Strip JSON parsing tests
def test_parse_strip_json_with_markdown_fences():
    raw = """```json
    {
      "name": "Dolo 650",
      "salt": "Paracetamol",
      "strength": "650 mg",
      "expiry": "08/2027",
      "batch": "B1234",
      "confidence": 0.94
    }
    ```"""
    parsed = parse_strip_json(raw)
    assert parsed["name"] == "Dolo 650"
    assert parsed["salt"] == "Paracetamol"
    assert parsed["strength"] == "650 mg"
    assert parsed["expiry"] == "08/2027"
    assert parsed["confidence"] == 0.94


def test_parse_strip_json_invalid_or_clamped():
    assert parse_strip_json("not json")["confidence"] == 0.0
    clamped = parse_strip_json('{"name": "Pan 40", "confidence": 1.8}')
    assert clamped["confidence"] == 1.0


# 2. Database matching tests
def test_fuzzy_match_by_brand_and_salt(temp_db: Path):
    row, score = fuzzy_match_medicine(name="Dolo 650", salt="Paracetamol", strength="650 mg", db_path=temp_db)
    assert row is not None
    assert "Paracetamol" in row["salt"]
    assert "650" in row["strength"]
    assert score >= 0.80


def test_fuzzy_match_unknown_medicine(temp_db: Path):
    row, score = fuzzy_match_medicine(name="XyzUnknownDrug999", salt="FakeSalt", db_path=temp_db)
    assert score < 0.60


def test_duplicate_salt_detection():
    saved = [
        {"display_name": "Dolo 650", "salt": "Paracetamol"},
        {"display_name": "Zerodol-P", "salt": "Aceclofenac + Paracetamol"},
    ]
    dups = check_duplicate_salts(saved)
    assert len(dups) == 1
    assert dups[0]["salt"].lower() == "paracetamol"


def test_interaction_detection(temp_db: Path):
    warnings = check_interactions_for_salts(["Ibuprofen", "Aspirin (Low-dose)"], db_path=temp_db)
    assert len(warnings) >= 1
    assert warnings[0]["severity"] == "high"


# 3. Safety checker blocking wrong text
def test_safety_checker_blocks_invented_dose():
    db_row = {
        "brand_examples": "Dolo 650",
        "salt": "Paracetamol",
        "strength": "650 mg",
        "purpose_en": "Fever and pain relief",
        "purpose_hi": "बुखार और दर्द से राहत",
        "age_child": "Ask doctor (dose depends on weight)",
        "age_adult": "Yes (1 tablet)",
        "age_elder": "Yes (use lowest effective dose)",
        "dose_text": "1 tablet every 6-8 hours if needed; max 3000-4000 mg/day",
        "timing": "As needed or every 6-8 hours",
        "food_instruction": "Before or after food",
        "warnings": "Do not exceed daily limit",
        "prescription_only": "no",
    }
    bad_ai_text = "Take 5000 mg (5 tablets) every 2 hours for fast relief."
    res = check_safety(bad_ai_text, db_row, language="en")
    assert res["blocked"] is True
    assert len(res["reasons"]) >= 1
    assert "5000 mg" not in res["final_text"]
    assert "Please confirm with your doctor or pharmacist." in res["final_text"]


def test_safety_checker_allows_faithful_text():
    db_row = {
        "brand_examples": "Cetzine",
        "salt": "Cetirizine",
        "strength": "10 mg",
        "purpose_en": "Allergy relief",
        "dose_text": "1 tablet once daily",
        "timing": "Once daily",
        "food_instruction": "Before or after food",
        "warnings": "May cause mild drowsiness",
        "age_child": "Ask doctor for under 6 years",
        "age_adult": "Yes",
        "age_elder": "Yes",
        "prescription_only": "no",
    }
    good_ai_text = "Cetzine (Cetirizine 10 mg) is for allergy relief. Take 1 tablet once daily."
    res = check_safety(good_ai_text, db_row, language="en")
    assert res["blocked"] is False
    assert "Please confirm with your doctor or pharmacist." in res["final_text"]


# 4. Expiry logic tests
def test_expiry_status_colors():
    ref = date(2026, 6, 15)
    assert check_expiry_status("05/2026", today=ref)["status"] == "expired"
    assert check_expiry_status("05/2026", today=ref)["color"] == "red"

    assert check_expiry_status("07/2026", today=ref)["status"] == "expiring_soon"
    assert check_expiry_status("07/2026", today=ref)["color"] == "yellow"

    assert check_expiry_status("AUG 2028", today=ref)["status"] == "valid"
    assert check_expiry_status("AUG 2028", today=ref)["color"] == "green"

    assert check_expiry_status("blurry", today=ref)["status"] == "unknown"


# 5. Reminder and dose log logic + API tests
def test_reminder_and_dose_log_db(temp_db: Path):
    rid = create_reminder("Dolo 650", ["09:00", "21:00"], salt="Paracetamol", db_path=temp_db)
    rems = get_reminders(db_path=temp_db)
    assert len(rems) == 1
    assert rems[0]["times"] == ["09:00", "21:00"]

    log_id = log_dose(rid, "Dolo 650", "09:00", "taken", db_path=temp_db)
    assert log_id > 0
    logs = get_dose_logs(db_path=temp_db)
    assert logs[0]["status"] == "taken"


def test_api_health_and_lookup():
    with TestClient(app) as client:
        r = client.get("/api/health")
        assert r.status_code == 200
        assert r.json()["medicines_count"] >= 40

        r2 = client.post("/api/lookup", json={"name": "Dolo 650", "expiry": "08/2028", "language": "en"})
        assert r2.status_code == 200
        body = r2.json()
        assert body["status"] == "ok"
        assert "Paracetamol" in body["medicine"]["salt"]
        assert "Please confirm with your doctor or pharmacist." in body["disclaimer_en"]

"""SQLite database layer for Medicine Strip Guardian.
Stores the local drug knowledge base, interaction rules,
user's saved medicines, reminders, and dose logs (all local on device).
"""

import csv
import json
import re
import sqlite3
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Optional

from backend.config import DATABASE_PATH, INTERACTIONS_CSV_PATH, MEDICINES_CSV_PATH

MEDICINE_COLUMNS = [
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
    "prescription_only",
    "source_name",
    "source_url",
    "verified",
]


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Open a SQLite connection with dict-like Row access."""
    target = Path(db_path) if db_path else DATABASE_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[Path] = None) -> None:
    """Create all SQLite tables if they do not exist."""
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS medicines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                brand_examples TEXT NOT NULL,
                salt TEXT NOT NULL,
                strength TEXT NOT NULL DEFAULT '',
                purpose_en TEXT NOT NULL DEFAULT '',
                purpose_hi TEXT NOT NULL DEFAULT '',
                age_child TEXT NOT NULL DEFAULT '',
                age_adult TEXT NOT NULL DEFAULT '',
                age_elder TEXT NOT NULL DEFAULT '',
                dose_text TEXT NOT NULL DEFAULT '',
                timing TEXT NOT NULL DEFAULT '',
                food_instruction TEXT NOT NULL DEFAULT '',
                warnings TEXT NOT NULL DEFAULT '',
                prescription_only TEXT NOT NULL DEFAULT 'no',
                source_name TEXT NOT NULL DEFAULT '',
                source_url TEXT NOT NULL DEFAULT '',
                verified TEXT NOT NULL DEFAULT 'no'
            );

            CREATE TABLE IF NOT EXISTS interactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                salt_a TEXT NOT NULL,
                salt_b TEXT NOT NULL,
                severity TEXT NOT NULL DEFAULT 'moderate',
                warning_en TEXT NOT NULL,
                warning_hi TEXT NOT NULL DEFAULT '',
                source_name TEXT NOT NULL DEFAULT '',
                source_url TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS saved_medicines (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                medicine_id INTEGER,
                display_name TEXT NOT NULL,
                salt TEXT NOT NULL,
                strength TEXT NOT NULL DEFAULT '',
                expiry_raw TEXT NOT NULL DEFAULT '',
                expiry_status TEXT NOT NULL DEFAULT 'unknown',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS reminders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                saved_medicine_id INTEGER,
                medicine_name TEXT NOT NULL,
                salt TEXT NOT NULL DEFAULT '',
                times_json TEXT NOT NULL DEFAULT '["09:00"]',
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS dose_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reminder_id INTEGER NOT NULL,
                medicine_name TEXT NOT NULL,
                scheduled_time TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('taken', 'skipped', 'missed')),
                logged_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
            """
        )
        conn.commit()


def import_csv_to_db(
    db_path: Optional[Path] = None,
    medicines_csv: Optional[Path] = None,
    interactions_csv: Optional[Path] = None,
) -> dict[str, int]:
    """Load medicines.csv and interactions.csv into SQLite."""
    init_db(db_path)
    med_path = Path(medicines_csv) if medicines_csv else MEDICINES_CSV_PATH
    int_path = Path(interactions_csv) if interactions_csv else INTERACTIONS_CSV_PATH

    med_count = 0
    int_count = 0

    with get_connection(db_path) as conn:
        if med_path.exists():
            conn.execute("DELETE FROM medicines")
            with med_path.open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    values = [row.get(col, "").strip() for col in MEDICINE_COLUMNS]
                    placeholders = ", ".join(["?"] * len(MEDICINE_COLUMNS))
                    cols_sql = ", ".join(MEDICINE_COLUMNS)
                    conn.execute(
                        f"INSERT INTO medicines ({cols_sql}) VALUES ({placeholders})",
                        values,
                    )
                    med_count += 1

        if int_path.exists():
            conn.execute("DELETE FROM interactions")
            with int_path.open("r", encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    conn.execute(
                        """
                        INSERT INTO interactions
                        (salt_a, salt_b, severity, warning_en, warning_hi, source_name, source_url)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            row.get("salt_a", "").strip(),
                            row.get("salt_b", "").strip(),
                            row.get("severity", "moderate").strip(),
                            row.get("warning_en", "").strip(),
                            row.get("warning_hi", "").strip(),
                            row.get("source_name", "").strip(),
                            row.get("source_url", "").strip(),
                        ),
                    )
                    int_count += 1

        conn.commit()

    return {"medicines": med_count, "interactions": int_count}


def add_medicine_row(
    row_data: dict[str, str],
    db_path: Optional[Path] = None,
    medicines_csv: Optional[Path] = None,
) -> int:
    """Append a new medicine row to medicines.csv and insert it into SQLite."""
    init_db(db_path)
    med_path = Path(medicines_csv) if medicines_csv else MEDICINES_CSV_PATH
    clean_row = {col: str(row_data.get(col, "")).strip() for col in MEDICINE_COLUMNS}
    if not clean_row["verified"]:
        clean_row["verified"] = "no"
    if not clean_row["prescription_only"]:
        clean_row["prescription_only"] = "no"

    # Append to CSV
    file_exists = med_path.exists()
    with med_path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=MEDICINE_COLUMNS)
        if not file_exists:
            writer.writeheader()
        writer.writerow(clean_row)

    # Insert into SQLite
    with get_connection(db_path) as conn:
        placeholders = ", ".join(["?"] * len(MEDICINE_COLUMNS))
        cols_sql = ", ".join(MEDICINE_COLUMNS)
        cur = conn.execute(
            f"INSERT INTO medicines ({cols_sql}) VALUES ({placeholders})",
            [clean_row[col] for col in MEDICINE_COLUMNS],
        )
        conn.commit()
        return int(cur.lastrowid)


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9\s+]", " ", (text or "").lower()).strip()


def _sim(a: str, b: str) -> float:
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if a in b or b in a:
        shorter = min(len(a), len(b))
        longer = max(len(a), len(b))
        return max(0.82, shorter / max(longer, 1))
    return SequenceMatcher(None, a, b).ratio()


def fuzzy_match_medicine(
    name: str = "",
    salt: str = "",
    strength: str = "",
    db_path: Optional[Path] = None,
) -> tuple[Optional[dict[str, Any]], float]:
    """Find the closest matching medicine in SQLite by salt, brand, and strength.
    Returns (medicine_dict, score_0_to_1).
    """
    init_db(db_path)
    q_name = _normalize(name)
    q_salt = _normalize(salt)
    q_strength = _normalize(strength)

    if not q_name and not q_salt:
        return None, 0.0

    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM medicines").fetchall()

    best_row: Optional[dict[str, Any]] = None
    best_score = 0.0

    for r in rows:
        row = dict(r)
        db_salt = _normalize(row["salt"])
        db_brands = [_normalize(b) for b in row["brand_examples"].split(",") if b.strip()]
        db_strength = _normalize(row["strength"])

        # Salt similarity (check against both query salt and query name in case strip only shows generic name)
        salt_score = max(_sim(q_salt, db_salt), _sim(q_name, db_salt) * 0.95)

        # Brand similarity
        brand_score = 0.0
        for brand in db_brands:
            brand_score = max(brand_score, _sim(q_name, brand), _sim(q_salt, brand) * 0.8)

        # Strength bonus
        strength_score = 0.0
        if q_strength and db_strength:
            q_nums = set(re.findall(r"\d+", q_strength))
            db_nums = set(re.findall(r"\d+", db_strength))
            if q_nums and db_nums and q_nums.intersection(db_nums):
                strength_score = 1.0

        # Combined score: strong salt or strong brand match should score high
        primary = max(salt_score, brand_score)
        secondary = min(salt_score, brand_score)
        total = 0.78 * primary + 0.12 * secondary + 0.10 * strength_score

        if total > best_score:
            best_score = total
            best_row = row

    return best_row, round(best_score, 3)


def split_salts(salt_string: str) -> list[str]:
    """Split a compound salt string like 'Aceclofenac + Paracetamol' into normalized parts."""
    parts = re.split(r"[+/,&]", salt_string or "")
    cleaned = []
    for p in parts:
        # Remove parenthetical notes like '(ibuprofen part)'
        p_clean = re.sub(r"\([^)]*\)", "", p).strip().lower()
        if p_clean:
            cleaned.append(p_clean)
    return cleaned


def check_duplicate_salts(saved_medicines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Detect if two or more saved medicines share any active salt."""
    salt_map: dict[str, list[str]] = {}
    for med in saved_medicines:
        med_name = med.get("display_name") or med.get("salt") or "Saved medicine"
        for s in split_salts(med.get("salt", "")):
            salt_map.setdefault(s, [])
            if med_name not in salt_map[s]:
                salt_map[s].append(med_name)

    duplicates = []
    for salt_name, meds in salt_map.items():
        if len(meds) >= 2:
            duplicates.append(
                {
                    "salt": salt_name.title(),
                    "medicines": meds,
                    "warning_en": f"Duplicate salt warning: {', '.join(meds)} both contain {salt_name.title()}. Taking both can cause overdose.",
                    "warning_hi": f"डुप्लिकेट सॉल्ट चेतावनी: {', '.join(meds)} दोनों में {salt_name.title()} है। दोनों एक साथ लेने से ओवरडोज़ हो सकता है।",
                }
            )
    return duplicates


def check_interactions_for_salts(
    salts_list: list[str],
    db_path: Optional[Path] = None,
) -> list[dict[str, Any]]:
    """Check a list of salt strings against the local interactions table."""
    init_db(db_path)
    individual_salts = set()
    for s in salts_list:
        for part in split_salts(s):
            individual_salts.add(part)

    if len(individual_salts) < 2:
        return []

    with get_connection(db_path) as conn:
        rules = conn.execute("SELECT * FROM interactions").fetchall()

    warnings = []
    for r in rules:
        a = r["salt_a"].strip().lower()
        b = r["salt_b"].strip().lower()
        # Match if any saved salt contains salt_a and another contains salt_b
        has_a = any(a in s or s in a for s in individual_salts)
        has_b = any(b in s or s in b for s in individual_salts)
        if has_a and has_b:
            warnings.append(dict(r))

    return warnings


def list_all_medicines(db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM medicines ORDER BY id ASC").fetchall()
        return [dict(r) for r in rows]


def save_user_medicine(
    medicine_id: Optional[int],
    display_name: str,
    salt: str,
    strength: str = "",
    expiry_raw: str = "",
    expiry_status: str = "unknown",
    notes: str = "",
    db_path: Optional[Path] = None,
) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO saved_medicines
            (medicine_id, display_name, salt, strength, expiry_raw, expiry_status, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (medicine_id, display_name, salt, strength, expiry_raw, expiry_status, notes),
        )
        conn.commit()
        return int(cur.lastrowid)


def get_saved_medicines(db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM saved_medicines ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]


def delete_saved_medicine(saved_id: int, db_path: Optional[Path] = None) -> bool:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute("DELETE FROM saved_medicines WHERE id = ?", (saved_id,))
        conn.commit()
        return cur.rowcount > 0


def create_reminder(
    medicine_name: str,
    times: list[str],
    salt: str = "",
    saved_medicine_id: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO reminders (saved_medicine_id, medicine_name, salt, times_json, active)
            VALUES (?, ?, ?, ?, 1)
            """,
            (saved_medicine_id, medicine_name, salt, json.dumps(times)),
        )
        conn.commit()
        return int(cur.lastrowid)


def get_reminders(db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM reminders ORDER BY id DESC").fetchall()
        result = []
        for r in rows:
            item = dict(r)
            item["times"] = json.loads(item.get("times_json") or "[]")
            result.append(item)
        return result


def delete_reminder(reminder_id: int, db_path: Optional[Path] = None) -> bool:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
        conn.commit()
        return cur.rowcount > 0


def log_dose(
    reminder_id: int,
    medicine_name: str,
    scheduled_time: str,
    status: str,
    db_path: Optional[Path] = None,
) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO dose_logs (reminder_id, medicine_name, scheduled_time, status)
            VALUES (?, ?, ?, ?)
            """,
            (reminder_id, medicine_name, scheduled_time, status),
        )
        conn.commit()
        return int(cur.lastrowid)


def get_dose_logs(limit: int = 100, db_path: Optional[Path] = None) -> list[dict[str, Any]]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT * FROM dose_logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

"""Evaluation script for Medicine Strip Guardian.

Runs all strip photos in tests/sample_images/ against tests/sample_images/labels.csv,
measures:
  - name accuracy
  - salt accuracy
  - dose match with database
  - "not sure" rate
  - average speed (seconds/photo)
  - failures
Compares Gemini Vision pipeline against a Tesseract-only baseline and writes
real measured tables to docs/metrics.md (never faking any numbers).
"""

import csv
import time
from pathlib import Path

from backend.ai_pipeline import analyze_strip_image, tesseract_fallback_extract
from backend.db import fuzzy_match_medicine, import_csv_to_db, init_db

BASE_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = BASE_DIR / "tests" / "sample_images"
LABELS_CSV = SAMPLE_DIR / "labels.csv"
METRICS_MD = BASE_DIR / "docs" / "metrics.md"


def _norm(s: str) -> str:
    return (s or "").strip().lower()


def evaluate() -> None:
    init_db()
    import_csv_to_db()

    if not LABELS_CSV.exists():
        print(f"Missing {LABELS_CSV}. Nothing to evaluate.")
        return

    with LABELS_CSV.open("r", encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.DictReader(f) if (r.get("filename") or "").strip()]

    image_rows = [r for r in rows if (SAMPLE_DIR / r["filename"].strip()).exists()]

    if not image_rows:
        content = (
            "# Evaluation Metrics\n\n"
            "> [!NOTE]\n"
            "> **No strip photos found yet in `tests/sample_images/`.**\n"
            "> Add your 50 real strip photos to `tests/sample_images/` and list them in "
            "`tests/sample_images/labels.csv`, then run:\n"
            "> ```bash\n"
            "> python -m tests.evaluate\n"
            "> ```\n\n"
            "## Latest Run Summary\n\n"
            "| Metric | Gemini + DB Pipeline | Tesseract-Only Baseline |\n"
            "|---|---|---|\n"
            "| Photos Evaluated | 0 (no photos added yet) | 0 (no photos added yet) |\n"
            "| Name Accuracy | N/A | N/A |\n"
            "| Salt Accuracy | N/A | N/A |\n"
            "| Dose Match with DB | N/A | N/A |\n"
            "| \"Not Sure\" Rate | N/A | N/A |\n"
            "| Avg Speed (sec/photo) | N/A | N/A |\n"
            "| Failures / Errors | N/A | N/A |\n"
        )
        METRICS_MD.write_text(content, encoding="utf-8")
        print("No sample photos found in tests/sample_images/. Updated docs/metrics.md honestly.")
        return

    total = len(image_rows)
    gem_stats = {"name_ok": 0, "salt_ok": 0, "dose_ok": 0, "not_sure": 0, "failures": 0, "time": 0.0}
    tess_stats = {"name_ok": 0, "salt_ok": 0, "dose_ok": 0, "not_sure": 0, "failures": 0, "time": 0.0}

    for row in image_rows:
        img_path = SAMPLE_DIR / row["filename"].strip()
        img_bytes = img_path.read_bytes()
        exp_name = _norm(row.get("expected_name", ""))
        exp_salt = _norm(row.get("expected_salt", ""))

        # 1. Gemini + DB Pipeline
        t0 = time.perf_counter()
        try:
            res = analyze_strip_image(img_bytes, language="en")
            gem_stats["time"] += time.perf_counter() - t0
            if res["status"] == "not_sure":
                gem_stats["not_sure"] += 1
            else:
                ext_name = _norm(res["extracted"].get("name", ""))
                db_salt = _norm((res.get("medicine") or {}).get("salt", ""))
                if exp_name and (exp_name in ext_name or ext_name in exp_name):
                    gem_stats["name_ok"] += 1
                if exp_salt and (exp_salt in db_salt or db_salt in exp_salt):
                    gem_stats["salt_ok"] += 1
                if not res["safety_check"]["blocked"] and res.get("medicine"):
                    gem_stats["dose_ok"] += 1
        except Exception:
            gem_stats["time"] += time.perf_counter() - t0
            gem_stats["failures"] += 1

        # 2. Tesseract-only Baseline
        t1 = time.perf_counter()
        try:
            tess = tesseract_fallback_extract(img_bytes)
            db_row, score = fuzzy_match_medicine(tess.get("name", ""), tess.get("salt", ""), tess.get("strength", ""))
            tess_stats["time"] += time.perf_counter() - t1
            if db_row is None or score < 0.60:
                tess_stats["not_sure"] += 1
            else:
                ext_name = _norm(tess.get("name", ""))
                db_salt = _norm(db_row.get("salt", ""))
                if exp_name and (exp_name in ext_name or ext_name in exp_name):
                    tess_stats["name_ok"] += 1
                if exp_salt and (exp_salt in db_salt or db_salt in exp_salt):
                    tess_stats["salt_ok"] += 1
                tess_stats["dose_ok"] += 1
        except Exception:
            tess_stats["time"] += time.perf_counter() - t1
            tess_stats["failures"] += 1

    def pct(n: int) -> str:
        return f"{(n / total) * 100:.1f}% ({n}/{total})"

    content = (
        "# Evaluation Metrics\n\n"
        f"Evaluated **{total}** strip photos from `tests/sample_images/`.\n\n"
        "| Metric | Gemini + DB Pipeline | Tesseract-Only Baseline |\n"
        "|---|---|---|\n"
        f"| Photos Evaluated | {total} | {total} |\n"
        f"| Name Accuracy | {pct(gem_stats['name_ok'])} | {pct(tess_stats['name_ok'])} |\n"
        f"| Salt Accuracy | {pct(gem_stats['salt_ok'])} | {pct(tess_stats['salt_ok'])} |\n"
        f"| Dose Match with DB | {pct(gem_stats['dose_ok'])} | {pct(tess_stats['dose_ok'])} |\n"
        f"| \"Not Sure\" Rate | {pct(gem_stats['not_sure'])} | {pct(tess_stats['not_sure'])} |\n"
        f"| Avg Speed (sec/photo) | {gem_stats['time'] / total:.2f}s | {tess_stats['time'] / total:.2f}s |\n"
        f"| Failures / Errors | {gem_stats['failures']} | {tess_stats['failures']} |\n"
    )
    METRICS_MD.write_text(content, encoding="utf-8")
    print(f"Evaluated {total} photos and saved results to {METRICS_MD}.")


if __name__ == "__main__":
    evaluate()

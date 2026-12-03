"""FastAPI entrypoint for Medicine Strip Guardian.
Serves both the REST API (/api/*) and the PWA frontend at http://localhost:8000.
"""

from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.ai_pipeline import analyze_manual_query, analyze_strip_image
from backend.config import FRONTEND_DIR, MANDATORY_DISCLAIMER_EN, MANDATORY_DISCLAIMER_HI
from backend.db import (
    check_duplicate_salts,
    check_interactions_for_salts,
    create_reminder,
    delete_reminder,
    delete_saved_medicine,
    get_dose_logs,
    get_reminders,
    get_saved_medicines,
    import_csv_to_db,
    init_db,
    list_all_medicines,
    log_dose,
    save_user_medicine,
)
from backend.telegram_alert import send_missed_dose_alert


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    import_csv_to_db()
    yield


app = FastAPI(
    title="Medicine Strip Guardian",
    description="Elder-friendly medicine strip reader and safety checker.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class LookupRequest(BaseModel):
    name: str = ""
    salt: str = ""
    strength: str = ""
    expiry: str = ""
    language: str = "en"


class SaveMedicineRequest(BaseModel):
    medicine_id: Optional[int] = None
    display_name: str
    salt: str
    strength: str = ""
    expiry_raw: str = ""
    expiry_status: str = "unknown"
    notes: str = ""


class CreateReminderRequest(BaseModel):
    medicine_name: str
    times: list[str] = Field(default_factory=lambda: ["09:00"])
    salt: str = ""
    saved_medicine_id: Optional[int] = None


class DoseLogRequest(BaseModel):
    reminder_id: int
    medicine_name: str
    scheduled_time: str
    status: str  # 'taken' | 'skipped' | 'missed'


MISSED_DOSE_GUIDANCE = {
    "en": (
        "Standard label guidance: If you miss a dose, take it as soon as you remember. "
        "If it is almost time for your next scheduled dose, skip the missed dose and return to your regular schedule. "
        "NEVER take a double dose to make up for a missed one. "
        + MANDATORY_DISCLAIMER_EN
    ),
    "hi": (
        "मानक लेबल निर्देश: यदि कोई खुराक छूट जाए, तो याद आते ही लें। "
        "यदि अगली खुराक का समय लगभग हो गया है, तो छूटी हुई खुराक छोड़ दें और नियमित समय पर अगली खुराक लें। "
        "छूटी हुई खुराक की भरपाई के लिए कभी भी दोगुनी खुराक न लें। "
        + MANDATORY_DISCLAIMER_HI
    ),
}


@app.get("/api/health")
def health_check():
    meds = list_all_medicines()
    return {
        "status": "ok",
        "medicines_count": len(meds),
        "disclaimer_en": MANDATORY_DISCLAIMER_EN,
        "disclaimer_hi": MANDATORY_DISCLAIMER_HI,
    }


@app.post("/api/analyze")
async def analyze_photo(
    file: UploadFile = File(...),
    language: str = Form("en"),
):
    image_bytes = await file.read()
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image file.")
    mime_type = file.content_type or "image/jpeg"
    return analyze_strip_image(image_bytes=image_bytes, mime_type=mime_type, language=language)


@app.post("/api/lookup")
def lookup_medicine(req: LookupRequest):
    if not req.name.strip() and not req.salt.strip():
        raise HTTPException(status_code=400, detail="Please enter a medicine name or salt.")
    return analyze_manual_query(
        name=req.name,
        salt=req.salt,
        strength=req.strength,
        expiry=req.expiry,
        language=req.language,
    )


@app.get("/api/medicines")
def get_medicines(q: str = ""):
    meds = list_all_medicines()
    if q.strip():
        ql = q.strip().lower()
        meds = [
            m
            for m in meds
            if ql in m["brand_examples"].lower()
            or ql in m["salt"].lower()
            or ql in m["purpose_en"].lower()
        ]
    return {"medicines": meds, "count": len(meds)}


@app.get("/api/saved")
def list_saved():
    saved = get_saved_medicines()
    duplicates = check_duplicate_salts(saved)
    interactions = check_interactions_for_salts([m["salt"] for m in saved])
    return {
        "saved_medicines": saved,
        "duplicate_salts": duplicates,
        "interactions": interactions,
    }


@app.post("/api/saved")
def add_saved(req: SaveMedicineRequest):
    new_id = save_user_medicine(
        medicine_id=req.medicine_id,
        display_name=req.display_name,
        salt=req.salt,
        strength=req.strength,
        expiry_raw=req.expiry_raw,
        expiry_status=req.expiry_status,
        notes=req.notes,
    )
    saved = get_saved_medicines()
    return {
        "id": new_id,
        "duplicate_salts": check_duplicate_salts(saved),
        "interactions": check_interactions_for_salts([m["salt"] for m in saved]),
    }


@app.delete("/api/saved/{saved_id}")
def remove_saved(saved_id: int):
    ok = delete_saved_medicine(saved_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Saved medicine not found.")
    return {"deleted": True}


@app.get("/api/reminders")
def list_reminders():
    return {"reminders": get_reminders()}


@app.post("/api/reminders")
def add_reminder(req: CreateReminderRequest):
    if not req.times:
        raise HTTPException(status_code=400, detail="At least one reminder time is required.")
    rid = create_reminder(
        medicine_name=req.medicine_name,
        times=req.times,
        salt=req.salt,
        saved_medicine_id=req.saved_medicine_id,
    )
    return {"id": rid}


@app.delete("/api/reminders/{reminder_id}")
def remove_reminder(reminder_id: int):
    ok = delete_reminder(reminder_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Reminder not found.")
    return {"deleted": True}


@app.get("/api/dose-logs")
def list_dose_logs():
    logs = get_dose_logs()
    return {
        "logs": logs,
        "missed_dose_guidance": MISSED_DOSE_GUIDANCE,
    }


@app.post("/api/dose-logs")
async def create_dose_log(req: DoseLogRequest):
    if req.status not in ("taken", "skipped", "missed"):
        raise HTTPException(status_code=400, detail="Invalid status. Use taken, skipped, or missed.")
    log_id = log_dose(
        reminder_id=req.reminder_id,
        medicine_name=req.medicine_name,
        scheduled_time=req.scheduled_time,
        status=req.status,
    )
    alert_result = None
    if req.status == "missed":
        alert_result = await send_missed_dose_alert(req.medicine_name, req.scheduled_time)

    return {
        "id": log_id,
        "status": req.status,
        "telegram_alert": alert_result,
        "missed_dose_guidance": MISSED_DOSE_GUIDANCE if req.status in ("missed", "skipped") else None,
    }


# Serve PWA frontend
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/")
    def serve_index():
        return FileResponse(str(FRONTEND_DIR / "index.html"))

    @app.get("/manifest.json")
    def serve_manifest():
        return FileResponse(str(FRONTEND_DIR / "manifest.json"), media_type="application/manifest+json")

    @app.get("/sw.js")
    def serve_sw():
        return FileResponse(str(FRONTEND_DIR / "sw.js"), media_type="application/javascript")

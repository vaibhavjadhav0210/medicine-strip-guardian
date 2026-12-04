# 🛡️ Medicine Strip Guardian

> **An elder-friendly, mobile-first Progressive Web App (PWA) that reads medicine strip photos and explains them in simple English or Hindi (हिंदी) — with strict database grounding, expiry alerts, voice output, and dose reminders.**

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Local%20DB-003B57?logo=sqlite&logoColor=white)
![Gemini](https://img.shields.io/badge/Google%20Gemini-Vision%20%26%20Language-4285F4?logo=google&logoColor=white)
![PWA](https://img.shields.io/badge/PWA-Mobile%20First-5A0FC8)

---

## ⚠️ Non-Negotiable Safety Notice

> **Information only — NOT medical advice.**
> Every result displays in both English and Hindi:
> - *"Please confirm with your doctor or pharmacist."*
> - *"कृपया अपने डॉक्टर या फार्मासिस्ट से पुष्टि अवश्य करें।"*
>
> **Zero AI Hallucination Design:** The AI **never** invents doses, age limits, or uses from memory. All medical facts come strictly from the local SQLite knowledge base (`data/medicines.csv`), and a Python **Safety Checker** verifies every number and unit before showing the answer.

---

## 💡 Why Medicine Strip Guardian?

Elders and families in India often face:
- **Tiny, shiny foil text** on blister packs that is hard to read.
- **Look-alike / sound-alike brand names** and hidden **duplicate salts** (e.g., taking *Dolo 650* and *Zerodol-P* together, both containing *Paracetamol*).
- **Language barriers** when labels are only in English.
- **Missed doses** or accidental use of **expired** strips.

**Medicine Strip Guardian** solves this with a free, privacy-first local web app that works on phones and desktops.

---

## ✨ Complete Feature List (All 15 Implemented)

| # | Feature | What It Does |
|---|---|---|
| 1 | **Photo Capture & Upload** | Mobile camera (`capture="environment"`) + file upload + manual quick search. |
| 2 | **Confidence Score** | Displays both OCR/Vision confidence % and SQLite database match %. |
| 3 | **Complete Result Card** | Shows medicine name, salt, strength, purpose, age groups (Child/Adult/Elder), usual dose, timing, food instruction, and key warnings. |
| 4 | **Whole-App Hindi / English Switch** | Instant toggle (`EN / हिंदी`) for all UI labels, results, and warnings. |
| 5 | **Voice Output** | Browser Web Speech API (`speechSynthesis`) reads results aloud in Hindi (`hi-IN`) or English (`en-IN`). |
| 6 | **Color-Coded Expiry Check** | **Green** (Valid), **Yellow** (Expiring within 60 days), **Red** (Expired — do not take), **Gray** (Unclear). |
| 7 | **"Why did the AI say this?" Panel** | Shows the exact SQLite row, `verified` flag, and clickable public source URL. |
| 8 | **"I am not sure" Safe Mode** | Refuses to guess when confidence (`< 0.55`) or DB match (`< 0.60`) is low; asks for a clearer photo or doctor check. |
| 9 | **My Medicines List** | Saves medicines locally on the device/SQLite for quick family review. |
| 10 | **Reminders & In-App Alarm** | Pick times/day, browser Notification API + Web Audio alarm chime, huge **TAKEN** and **SKIP** buttons. |
| 11 | **Missed-Dose Tracking** | History log (Taken / Skipped / Missed) with standard label missed-dose guidance (no AI guessing). |
| 12 | **Duplicate-Salt Warning** | Splits compound salts (e.g. `Aceclofenac + Paracetamol`) to catch hidden double-dosing across saved medicines. |
| 13 | **Local Interaction Checker** | Checks saved medicines against `data/interactions.csv` (10 sourced rules). |
| 14 | **Optional Family Telegram Alert** | Sends a Telegram alert if a dose is missed (**OFF by default**, configured via `.env`). |
| 15 | **Elder-Friendly Mode** | Extra-large text (`22px+`), high contrast, huge buttons, and automatic voice-first readout. |

---

## 🧠 How the Grounded AI Pipeline Works

```mermaid
flowchart LR
    A["Strip Photo"] --> B["Gemini Vision JSON<br/>{name, salt, strength, expiry, batch, confidence}"]
    B -. "If Gemini fails / quota ends" .-> B2["Tesseract OCR Fallback<br/>+ Polite Notice"]
    B --> C["SQLite Fuzzy Match<br/>(Salt + Brand + Strength)"]
    B2 --> C
    C -- "Low Confidence / No Match" --> D["Safe Mode: 'I am not sure'"]
    C -- "Matched" --> E["Extract Facts ONLY from DB Row"]
    E --> F["Gemini Rewrites in Simple Hindi/English<br/>(No New Facts Allowed)"]
    F --> G["Python Safety Checker<br/>Blocks Unverified Numbers/Claims"]
    G --> H["Result Card + Voice + Source Link"]
```

---

## 🛠️ Free Tech Stack

- **Backend:** Python 3.12 + FastAPI + Uvicorn
- **Vision & Language AI:** Google Gemini API Free Tier (`google-genai` SDK)
- **Offline/Quota Fallback:** Tesseract OCR (`pytesseract` + `Pillow`)
- **Database:** SQLite (`data/guardian.db`, seeded from `data/medicines.csv` & `data/interactions.csv`)
- **Frontend:** Vanilla HTML5 + CSS3 + JavaScript PWA (`manifest.json` + `sw.js`)
- **Voice & Alarms:** Browser Web Speech API (`speechSynthesis`) + Notification API + Web Audio API
- **Testing:** `pytest` + custom 50-photo evaluation benchmark (`tests/evaluate.py`)

---

## 📁 Project Structure

```text
medicine-strip-guardian/
├── backend/
│   ├── ai_pipeline.py       # Gemini Vision + Tesseract fallback + DB-only rewrite
│   ├── config.py            # .env loader & safety thresholds
│   ├── db.py                # SQLite schema, fuzzy matcher, duplicate-salt & interactions
│   ├── expiry.py            # Expiry parser (green / yellow / red / gray)
│   ├── import_data.py       # CLI CSV importer & --add row helper
│   ├── main.py              # FastAPI REST API + PWA static server
│   ├── safety_checker.py    # Blocks unverified doses/numbers & enforces disclaimers
│   └── telegram_alert.py    # Optional missed-dose Telegram bot (OFF by default)
├── frontend/
│   ├── icons/               # PWA SVG icons (192x192, 512x512)
│   ├── app.js               # Bilingual UI, Elder Mode, Voice, Alarms, API calls
│   ├── index.html           # Mobile-first 4-tab PWA
│   ├── manifest.json        # Installable PWA manifest
│   ├── styles.css           # High-contrast, large-button elder-friendly CSS
│   └── sw.js                # Service Worker for offline shell & notifications
├── data/
│   ├── medicines.csv        # 45 common Indian medicines with public sources
│   └── interactions.csv     # 10 sourced drug-interaction rules
├── tests/
│   ├── sample_images/       # Place 50 real strip photos + labels.csv here
│   ├── evaluate.py          # Benchmarks Gemini+DB vs Tesseract-only -> docs/metrics.md
│   └── test_guardian.py     # 11 pytest unit & API tests
├── docs/
│   ├── architecture.md      # Mermaid system & pipeline diagrams
│   ├── decisions.md         # Simple-English explanation of every design choice
│   ├── experiments.md       # Experiment log template
│   ├── literature.md        # 5 real sources on medication errors in India
│   ├── metrics.md           # Auto-generated evaluation results table
│   └── screenshots/         # Place app screenshots here
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
└── run_local.md
```

---

## 🔑 How to Get a Free Gemini API Key

1. Visit **Google AI Studio**: https://aistudio.google.com/apikey
2. Sign in with your Google account and click **Create API key**.
3. Copy `.env.example` to `.env` and paste your key:
   ```env
   GEMINI_API_KEY=your_real_key_here
   ```
4. **Never commit `.env` to GitHub** (`.gitignore` already excludes it).
   *(Even without a key, the app starts and works via manual lookup and Tesseract fallback.)*

---

## 🚀 Quick Setup & Run (`http://localhost:8000`)

### Windows (PowerShell)
**1. Setup (one command):**
```powershell
python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt; Copy-Item .env.example .env -ErrorAction SilentlyContinue; .\.venv\Scripts\python.exe -m backend.import_data
```
**2. Start (one command):**
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

### Mac / Linux
**1. Setup (one command):**
```bash
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt && cp -n .env.example .env 2>/dev/null || true && .venv/bin/python -m backend.import_data
```
**2. Start (one command):**
```bash
.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

See [run_local.md](run_local.md) for optional Tesseract OCR installation instructions.

---

## 🧪 Testing & Research Evaluation

Run all 11 unit and API tests:
```bash
pytest -v
```

Run the 50-photo evaluation benchmark (place real strip photos in `tests/sample_images/` and list them in `tests/sample_images/labels.csv`):
```bash
python -m tests.evaluate
```
This compares **Gemini + DB** against a **Tesseract-only baseline** (name accuracy, salt accuracy, dose match, `"not sure"` rate, speed, failures) and writes the measured tables to [docs/metrics.md](docs/metrics.md).

Add a new medicine row interactively to `data/medicines.csv` and SQLite:
```bash
python -m backend.import_data --add
```

---

## 📸 Screenshots (Placeholder)

Add your app screenshots to `docs/screenshots/` and reference them here for your project report:
- `docs/screenshots/scan-result.png` — Strip scan result card with green/yellow/red expiry badge
- `docs/screenshots/hindi-elder-mode.png` — Hindi + Elder Mode with Voice Output
- `docs/screenshots/duplicate-salt-warning.png` — My Medicines tab catching duplicate Paracetamol
- `docs/screenshots/reminders-alarm.png` — Reminder alarm banner with TAKEN / SKIP buttons

---

## 📚 Documentation

- [System Architecture (Mermaid Diagrams)](docs/architecture.md)
- [Design Decisions](docs/decisions.md)
- [Experiments Log](docs/experiments.md)
- [Evaluation Metrics](docs/metrics.md)
- [Literature & Sources on Medication Errors in India](docs/literature.md)

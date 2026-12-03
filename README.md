# Medicine Strip Guardian

An elder-friendly, mobile-first web app (PWA) that reads a medicine strip photo and explains it in simple **English** or **Hindi (हिंदी)** — with strict safety checks, voice output, expiry alerts, duplicate-salt warnings, and dose reminders.

> **SAFETY NOTE (NON-NEGOTIABLE)**
> This app is for **information only, not medical advice**. Every result shows:
> **"Please confirm with your doctor or pharmacist."**
> The AI never invents doses, age limits, or purposes from memory — all medical facts come strictly from the local SQLite database (`data/medicines.csv`), verified by a Python safety checker.

---

## Features

- **Photo Capture / Upload**: Mobile camera support (`capture="environment"`) or file upload, plus manual name/salt search.
- **Grounded AI Pipeline**: Gemini Vision reads the strip JSON -> SQLite fuzzy match -> Gemini rewrites only database facts in simple Hindi or English -> Python Safety Checker blocks any unverified numbers or claims.
- **Free Tesseract OCR Fallback**: If Gemini API is missing or quota ends, local Tesseract OCR runs automatically with a polite notice.
- **"I am not sure" Safe Mode**: If confidence or database match is low, the app refuses to guess and asks for a clearer photo or doctor check.
- **Expiry Check**: Color-coded status (`green` = valid, `yellow` = expiring within 60 days, `red` = expired).
- **Voice Output**: Built-in browser `speechSynthesis` reads results aloud in Hindi or English.
- **Elder-Friendly Mode**: Extra-large text, high contrast, huge buttons, voice-first readout.
- **"Why did the AI say this?" Panel**: Shows the exact database row, `verified` status, and clickable public source link.
- **My Medicines + Duplicate-Salt & Interaction Alerts**: Warns if two saved medicines share the same active salt (e.g., `Dolo 650` + `Zerodol-P` both contain `Paracetamol`) or interact (`data/interactions.csv`).
- **Reminders & Missed-Dose Tracking**: Set times per day, get browser notifications + in-app alarm sound, tap big **TAKEN** or **SKIP** buttons, and view history with standard label missed-dose guidance.
- **Optional Family Telegram Alert**: OFF by default; enable in `.env` if you want missed doses sent to a family Telegram chat.

---

## Screenshots

*(Add your app screenshots to `docs/screenshots/` and link them here for your report.)*
- `docs/screenshots/scan-result.png`
- `docs/screenshots/hindi-elder-mode.png`
- `docs/screenshots/reminders-alarm.png`

---

## How to Get a Free Gemini API Key

1. Go to Google AI Studio: https://aistudio.google.com/apikey
2. Sign in with your Google account and click **Create API key**.
3. Copy `.env.example` to `.env` and paste your key:
   ```env
   GEMINI_API_KEY=your_real_key_here
   ```
4. Never commit `.env` to GitHub (`.gitignore` already excludes it).

---

## Quick Setup & Run

See [run_local.md](run_local.md) for exact one-command setup and start instructions for Windows and Mac/Linux.

Once started, open: **http://localhost:8000**

---

## How to Test & Evaluate

Run unit and API tests:
```bash
pytest -v
```

Run the 50-photo evaluation benchmark (place photos in `tests/sample_images/` and list them in `tests/sample_images/labels.csv`):
```bash
python -m tests.evaluate
```
Results are saved automatically to `docs/metrics.md`.

Add a new medicine to the knowledge base:
```bash
python -m backend.import_data --add
```

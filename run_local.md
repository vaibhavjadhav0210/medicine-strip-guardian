# How to Run Locally

The app runs at **http://localhost:8000**.

---

## Windows (PowerShell)

**1. Setup (one command):**
```powershell
python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r requirements.txt; Copy-Item .env.example .env -ErrorAction SilentlyContinue; .\.venv\Scripts\python.exe -m backend.import_data
```

*(Open `.env` and add your free `GEMINI_API_KEY`. Even without a key, the app runs using manual lookup and Tesseract fallback.)*

**2. Start (one command):**
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## Mac / Linux (Bash/Zsh)

**1. Setup (one command):**
```bash
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt && cp -n .env.example .env 2>/dev/null || true && .venv/bin/python -m backend.import_data
```

**2. Start (one command):**
```bash
.venv/bin/python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

---

## Optional: Install Tesseract OCR (for offline/quota fallback)
- **Windows:** `winget install UB-Mannheim.TesseractOCR` (then add `C:\Program Files\Tesseract-OCR` to PATH)
- **Mac:** `brew install tesseract`
- **Ubuntu/Debian:** `sudo apt install tesseract-ocr`

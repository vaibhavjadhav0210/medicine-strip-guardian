# Design Decisions

Written in simple English so any 3rd-semester AI/ML student can explain every choice in a viva or report.

1. **Ground-Truth SQLite Knowledge Base instead of Pure LLM Answers**
   - *Why:* Large language models can hallucinate doses or age limits. By storing doses, purposes, and warnings in `data/medicines.csv` -> SQLite, the AI never invents medical facts.

2. **Two-Step Gemini Usage (Extract JSON -> Rewrite DB Facts) + Safety Checker**
   - *Why:* Gemini Vision is great at reading curved, shiny blister packs. After matching the salt/brand in SQLite, Gemini only simplifies the language into Hindi or English. The Python `safety_checker.py` then checks every number and unit (like `650 mg` or `1 tablet`) against the database row and blocks the response if anything differs.

3. **Tesseract OCR Fallback**
   - *Why:* Free-tier APIs have rate limits and quotas. If `GEMINI_API_KEY` is missing or the quota runs out, the app falls back to free local Tesseract OCR and shows a polite notice.

4. **"I am not sure" Safe Mode**
   - *Why:* Guessing on blurry photos or unknown medicines is dangerous. Any confidence below `0.55` or database match below `0.60` triggers the safe "I am not sure" screen.

5. **Vanilla HTML + CSS + JavaScript PWA (No Heavy Frontend Build Tools)**
   - *Why:* Easy to run with one command (`uvicorn backend.main:app`), works offline via Service Worker, installs on mobile home screens, and supports large elder-friendly buttons and Web Speech API (`speechSynthesis`) out of the box.

6. **Duplicate-Salt & Local Interaction Rules**
   - *Why:* Many Indian combination drugs (like `Zerodol-P` and `Dolo 650`) share `Paracetamol`. Splitting compound salts by `+` catches accidental double-dosing. `data/interactions.csv` provides simple, sourced interaction alerts.

7. **Privacy-First Local Storage + Optional Telegram Alert (OFF by default)**
   - *Why:* Elder health data stays on the user's device/SQLite. Family missed-dose alerts via Telegram are strictly opt-in via `.env`.

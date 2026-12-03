# System Architecture

Medicine Strip Guardian uses a **grounding-first AI pipeline**: AI is only allowed to read the printed strip and rewrite verified database facts into simple language. All medical facts come strictly from the local SQLite knowledge base.

## 1. End-to-End AI & Safety Pipeline

```mermaid
flowchart TD
    A["User Takes or Uploads Strip Photo"] --> B["FastAPI /api/analyze"]
    B --> C{"Gemini Vision API Available?"}
    C -- Yes --> D["Gemini Vision: Extract JSON {name, salt, strength, expiry, batch, confidence}"]
    C -- No / Quota Ends --> E["Tesseract OCR Fallback + Polite Notice"]
    D --> F["Expiry Checker: Valid / Expiring Soon / Expired"]
    E --> F
    F --> G["SQLite Fuzzy Match (salt + brand + strength)"]
    G --> H{"Match >= 0.60 AND Confidence >= 0.55?"}
    H -- No --> I["Safe Mode: 'I am not sure' + Ask for clearer photo or doctor check"]
    H -- Yes --> J["Build Facts from SQLite Row Only"]
    J --> K["Gemini Rewrite in Simple Hindi or English (No New Facts)"]
    K --> L["Safety Checker: Compare Numbers, Units & Age/Rx Rules with DB"]
    L -- Mismatch Found --> M["BLOCK AI Text & Use Exact DB Template"]
    L -- Passed --> N["Show Result Card + Voice Output + 'Why did the AI say this?' + Mandatory Disclaimer"]
    M --> N
```

## 2. Local Storage & Reminder Architecture

```mermaid
flowchart LR
    PWA["Mobile-First PWA (HTML/CSS/JS + Service Worker)"] <--> API["FastAPI Backend (localhost:8000)"]
    API <--> DB["Local SQLite (data/guardian.db)"]
    CSV["data/medicines.csv & data/interactions.csv"] --> DB
    PWA --> Speech["Web Speech API (Hindi / English Voice)"]
    PWA --> Notif["Browser Notification API + In-App Alarm Chime"]
    API -. Optional OFF by default .-> TG["Telegram Bot Family Alert"]
```

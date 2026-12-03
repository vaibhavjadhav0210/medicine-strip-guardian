"""Configuration loader for Medicine Strip Guardian.
Reads settings from .env without hardcoding any API keys.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Base project directory (d:\Medicine Strip Guardian)
BASE_DIR = Path(__file__).resolve().parent.parent

# Load .env file if present
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
FRONTEND_DIR = BASE_DIR / "frontend"

MEDICINES_CSV_PATH = DATA_DIR / "medicines.csv"
INTERACTIONS_CSV_PATH = DATA_DIR / "interactions.csv"

_db_env = os.getenv("DATABASE_PATH", "data/guardian.db")
DATABASE_PATH = Path(_db_env) if Path(_db_env).is_absolute() else (BASE_DIR / _db_env)

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"

# Optional Telegram family alert (OFF by default)
TELEGRAM_ALERTS_ENABLED = os.getenv("TELEGRAM_ALERTS_ENABLED", "false").strip().lower() == "true"
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()

# Safety thresholds
MIN_CONFIDENCE_THRESHOLD = 0.55
MIN_MATCH_SCORE_THRESHOLD = 0.60

MANDATORY_DISCLAIMER_EN = "Please confirm with your doctor or pharmacist."
MANDATORY_DISCLAIMER_HI = "कृपया अपने डॉक्टर या फार्मासिस्ट से पुष्टि अवश्य करें।"

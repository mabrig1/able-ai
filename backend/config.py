"""Runtime configuration read from environment variables."""

import os
from pathlib import Path

APP_NAME = "AccessUA Nigeria API"
APP_VERSION = "3.0.0"

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = ROOT_DIR / "frontend"
SAMPLE_CSV_PATH = ROOT_DIR / "data" / "sample_microdata.csv"
DEFAULT_DB_PATH = ROOT_DIR / "data" / "accessua.db"


def db_path() -> Path:
    custom = os.environ.get("ACCESSUA_DB_PATH")
    path = Path(custom) if custom else DEFAULT_DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def cors_origins() -> list:
    raw = os.environ.get("ACCESSUA_CORS_ORIGINS", "*")
    return [o.strip() for o in raw.split(",") if o.strip()] or ["*"]


def max_upload_bytes() -> int:
    try:
        mb = float(os.environ.get("ACCESSUA_MAX_UPLOAD_MB", "15"))
    except ValueError:
        mb = 15.0
    return int(mb * 1024 * 1024)

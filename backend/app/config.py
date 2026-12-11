"""Application settings, read from environment variables / backend/.env (see .env.example)."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

_ENV_FILE = Path(os.environ.get("ENV_PATH") or BACKEND_DIR / ".env")   # the installed app keeps it in %APPDATA%\CollabIQ
try:  # load backend/.env when python-dotenv is installed
    from dotenv import load_dotenv
    load_dotenv(_ENV_FILE)
except ImportError:  # pragma: no cover - tiny fallback reader
    if _ENV_FILE.exists():
        for _line in _ENV_FILE.read_text(encoding="utf-8").splitlines():
            if "=" in _line and not _line.lstrip().startswith("#"):
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


class Settings:
    APP_NAME = "CollabIQ"
    DB_PATH = _env("DB_PATH", str(BACKEND_DIR / "collabiq.db"))
    JWT_SECRET = _env("JWT_SECRET", "change-me-in-production-please-32chars-min")
    JWT_ALGORITHM = "HS256"
    JWT_EXPIRE_MINUTES = int(_env("JWT_EXPIRE_MINUTES", "720"))
    CORS_ORIGINS = [o.strip() for o in _env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173,http://localhost:5299,http://127.0.0.1:5299").split(",") if o.strip()]
    GEMINI_API_KEY = _env("GEMINI_API_KEY")          # optional, backend only - never sent to the browser
    GEMINI_MODEL = _env("GEMINI_MODEL", "gemini-flash-latest")
    SEED_DEMO_DATA = _env("SEED_DEMO_DATA", "true").lower() == "true"
    # Online server (setup-server.sh): these accounts may manage the Gemini key from the web (comma-separated emails)
    ADMIN_EMAILS = {e.strip().lower() for e in _env("ADMIN_EMAILS").split(",") if e.strip()}
    MAX_UPLOAD_MB = int(_env("MAX_UPLOAD_MB", "25"))
    ENV_PATH = _env("ENV_PATH", str(BACKEND_DIR / ".env"))    # where the in-app AI settings are saved
    FRONTEND_DIST = Path(_env("FRONTEND_DIST", str(BACKEND_DIR.parent / "frontend" / "dist")))
    MEDIA_DIR = _env("MEDIA_DIR", str(Path(DB_PATH).resolve().parent / "media"))   # voice notes


settings = Settings()

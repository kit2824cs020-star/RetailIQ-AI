"""Central configuration, read from environment variables (see .env.example)."""
import os

try:  # python-dotenv is optional at runtime (Docker injects env vars directly)
    from dotenv import load_dotenv
    load_dotenv()
except Exception:  # pragma: no cover
    pass


def _csv(name: str, default: str) -> list[str]:
    return [x.strip() for x in os.getenv(name, default).split(",") if x.strip()]


MONGODB_URL = os.getenv("MONGODB_URL", "mongodb://localhost:27017")
MONGODB_DB = os.getenv("MONGODB_DB", "smart_grocery_ai")
CORS_ORIGINS = _csv("CORS_ORIGINS", "http://localhost:3000")
# Optional regex, e.g. https://.*\.vercel\.app  (allows Vercel preview deployments)
CORS_ORIGIN_REGEX = os.getenv("CORS_ORIGIN_REGEX", "")

JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "12"))

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
AI_SERVICE_URL = os.getenv("AI_SERVICE_URL", "").rstrip("/")
AI_SERVICE_TIMEOUT = int(os.getenv("AI_SERVICE_TIMEOUT", "300"))

TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Kolkata")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "8"))
ENV = os.getenv("APP_ENV", "development")


def jwt_secret() -> str:
    """Fail loudly in production if the secret is missing; dev gets a stable warning-secret."""
    if JWT_SECRET:
        return JWT_SECRET
    if ENV == "production":
        raise RuntimeError("JWT_SECRET must be set when APP_ENV=production")
    return "dev-only-insecure-secret-change-me"

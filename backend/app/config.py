import os
import tempfile


def _resolve_writable_dir(default_dir: str, folder_name: str) -> str:
    """Use the system temp directory (/tmp on Vercel Linux) when serverless or read-only."""
    tmp_fallback = os.path.join(tempfile.gettempdir(), folder_name)
    if os.getenv("VERCEL") or os.getenv("VERCEL_ENV"):
        os.makedirs(tmp_fallback, exist_ok=True)
        return tmp_fallback
    try:
        os.makedirs(default_dir, exist_ok=True)
        probe = os.path.join(default_dir, ".write_test")
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        return default_dir
    except OSError:
        os.makedirs(tmp_fallback, exist_ok=True)
        return tmp_fallback


class Settings:
    PROJECT_NAME: str = "PriceVision AI"
    API_V1_STR: str = "/api"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "supersecretkeyforpricevisionai2026")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    MONGODB_URL: str = os.getenv("MONGODB_URL", "")
    DATABASE_NAME: str = os.getenv("DATABASE_NAME", "pricevision_ai")

    _BACKEND_ROOT: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _DATA_DIR: str = _resolve_writable_dir(
        os.path.join(_BACKEND_ROOT, "data"),
        "pricevision_data",
    )
    FALLBACK_DB_PATH: str = os.path.join(_DATA_DIR, "pricevision.db")

    UPLOAD_DIR: str = _resolve_writable_dir(
        os.path.join(_BACKEND_ROOT, "uploads"),
        "pricevision_uploads",
    )

    # Provider Settings
    MOCK_PROVIDER_DELAY: float = 0.5  # Simulate latency for web queries


settings = Settings()

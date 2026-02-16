from functools import lru_cache
import os
from pathlib import Path
from typing import Any, Dict

from dotenv import load_dotenv

try:
    from pydantic_settings import BaseSettings, SettingsConfigDict

    _HAS_PYDANTIC_SETTINGS = True
except ModuleNotFoundError:
    from pydantic import BaseModel

    _HAS_PYDANTIC_SETTINGS = False

    class BaseSettings(BaseModel):  # type: ignore[misc]
        pass

    def SettingsConfigDict(**kwargs):  # type: ignore[no-redef]
        return kwargs


if _HAS_PYDANTIC_SETTINGS:
    class Settings(BaseSettings):
        model_config = SettingsConfigDict(
            env_file=".env",
            env_file_encoding="utf-8",
            extra="ignore",
        )

        APP_NAME: str = "Event Marketplace API"
        APP_ENV: str = "production"
        LOG_LEVEL: str = "INFO"

        MONGO_URL: str
        DB_NAME: str

        JWT_SECRET_KEY: str
        JWT_ALGORITHM: str = "HS256"
        JWT_EXPIRE_MINUTES: int = 60 * 24 * 7

        RAZORPAY_KEY_ID: str
        RAZORPAY_KEY_SECRET: str

        CORS_ORIGINS: str = "*"
else:
    class Settings(BaseSettings):
        APP_NAME: str = "Event Marketplace API"
        APP_ENV: str = "production"
        LOG_LEVEL: str = "INFO"

        MONGO_URL: str
        DB_NAME: str

        JWT_SECRET_KEY: str
        JWT_ALGORITHM: str = "HS256"
        JWT_EXPIRE_MINUTES: int = 60 * 24 * 7

        RAZORPAY_KEY_ID: str
        RAZORPAY_KEY_SECRET: str

        CORS_ORIGINS: str = "*"

        @classmethod
        def from_env(cls) -> "Settings":
            # fallback path: load .env manually when pydantic-settings is unavailable
            backend_dir = Path(__file__).resolve().parents[1]
            load_dotenv(backend_dir / ".env")

            env_map: Dict[str, Any] = {
                "APP_NAME": os.getenv("APP_NAME", "Event Marketplace API"),
                "APP_ENV": os.getenv("APP_ENV", "production"),
                "LOG_LEVEL": os.getenv("LOG_LEVEL", "INFO"),
                "MONGO_URL": os.getenv("MONGO_URL"),
                "DB_NAME": os.getenv("DB_NAME"),
                "JWT_SECRET_KEY": os.getenv("JWT_SECRET_KEY"),
                "JWT_ALGORITHM": os.getenv("JWT_ALGORITHM", "HS256"),
                "JWT_EXPIRE_MINUTES": int(os.getenv("JWT_EXPIRE_MINUTES", str(60 * 24 * 7))),
                "RAZORPAY_KEY_ID": os.getenv("RAZORPAY_KEY_ID"),
                "RAZORPAY_KEY_SECRET": os.getenv("RAZORPAY_KEY_SECRET"),
                "CORS_ORIGINS": os.getenv("CORS_ORIGINS", "*"),
            }
            missing = [k for k in ("MONGO_URL", "DB_NAME", "JWT_SECRET_KEY", "RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET") if not env_map.get(k)]
            if missing:
                raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")
            return cls(**env_map)


@lru_cache
def get_settings() -> Settings:
    if _HAS_PYDANTIC_SETTINGS:
        return Settings()
    return Settings.from_env()

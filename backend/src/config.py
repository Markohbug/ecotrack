import re

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import PostgresDsn, model_validator


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Database
    DATABASE_URL: PostgresDsn
    DATABASE_POOL_SIZE: int = 20
    DATABASE_MAX_OVERFLOW: int = 10
    DATABASE_ECHO: bool = False

    # JWT
    JWT_SECRET: str
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 10080  # 7 days
    JWT_EXPIRES_IN: str | None = None  # alternative format e.g. "7d"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"

    # CORS
    CORS_ORIGINS: str = "http://localhost:3000"

    @model_validator(mode="after")
    def parse_jwt_expires_in(self) -> "Settings":
        if self.JWT_EXPIRES_IN is not None:
            m = re.match(r"^(\d+)([dhms])$", self.JWT_EXPIRES_IN.strip(), re.IGNORECASE)
            if m:
                multipliers = {"d": 1440, "h": 60, "m": 1, "s": 1 / 60}
                self.JWT_EXPIRE_MINUTES = int(int(m.group(1)) * multipliers[m.group(2).lower()])
        return self

    # Environment
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    # File uploads
    MAX_FILE_SIZE: int = 5_242_880
    UPLOAD_DIR: str = "./uploads"

    # Payment gateways
    PAYSTACK_PUBLIC_KEY: str | None = None
    PAYSTACK_SECRET_KEY: str | None = None
    FLUTTERWAVE_PUBLIC_KEY: str | None = None
    FLUTTERWAVE_SECRET_KEY: str | None = None

    # Google Maps
    GOOGLE_MAPS_API_KEY: str | None = None

    # Firebase push notifications
    FIREBASE_PROJECT_ID: str | None = None
    FIREBASE_CLIENT_EMAIL: str | None = None
    FIREBASE_PRIVATE_KEY: str | None = None

    # SMTP
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USER: str | None = None
    SMTP_PASS: str | None = None
    SMTP_FROM: str | None = None


settings = Settings()

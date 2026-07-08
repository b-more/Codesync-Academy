from pydantic_settings import BaseSettings
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://codesync:codesync123@db:5432/codesync_academy"

    # Redis
    REDIS_URL: str = "redis://redis:6379"

    # Security
    SECRET_KEY: str = "dev-secret-key-change-in-production"
    JWT_SECRET: str = "dev-jwt-secret-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480  # 8 hours for admin sessions
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Email
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: Optional[str] = None
    SMTP_PASSWORD: Optional[str] = None
    EMAIL_FROM_NAME: str = "CodeSync Academy"
    EMAIL_FROM: Optional[str] = None

    # SMS
    SMS_API_URL: Optional[str] = None
    SMS_USERNAME: Optional[str] = None
    SMS_PASSWORD: Optional[str] = None
    SMS_SHORTCODE: Optional[str] = None
    SMS_SENDER_ID: Optional[str] = None
    SMS_API_KEY: Optional[str] = None

    # Payment
    CGRATE_API_URL: Optional[str] = None
    CGRATE_API_KEY: Optional[str] = None
    CGRATE_SECRET: Optional[str] = None
    CGRATE_CALLBACK_URL: Optional[str] = None

    # App URLs
    WEBSITE_URL: str = "https://codesyncacademy.com"
    STUDENT_PORTAL_URL: str = "https://portal.codesyncacademy.com"
    ADMIN_PANEL_URL: str = "https://admin.codesyncacademy.com"
    API_URL: str = "https://codesyncacademy.com/api"

    # File Upload
    MAX_UPLOAD_SIZE: str = "50MB"
    ALLOWED_EXTENSIONS: str = "pdf,pptx,ppt,doc,docx,mp4,webm,jpg,jpeg,png,gif"
    UPLOAD_DIR: str = "/app/uploads"

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

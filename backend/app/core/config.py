"""EcoTrace backend configuration loaded strictly from environment variables."""
from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "EcoTrace API"
    api_prefix: str = "/api"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database (defaults to local SQLite so app runs without paid services)
    database_url: str = "sqlite:///./ecotrace_dev.db"

    # Security / JWT
    jwt_secret_key: str = "dev-only-change-in-production-ecotrace-secret-key"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    admin_bootstrap_token: str = ""

    # Supabase (optional in local standalone dev)
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    supabase_jwt_secret: str = ""
    supabase_storage_bucket: str = "ecotrace-uploads"

    # Uploads
    local_upload_dir: str = "./uploads"
    max_upload_size_mb: int = 8

    # Domain rules
    geofence_radius_meters: float = 150.0
    max_gps_accuracy_meters: float = 100.0
    otp_expire_minutes: int = 10
    otp_max_attempts: int = 5
    otp_resend_cooldown_seconds: int = 60
    bulk_group_distance_km: float = 2.0
    supported_service_cities: str = "Chennai,Bengaluru,Coimbatore,Madurai,Hyderabad,Mumbai,Delhi"

    # Email OTP delivery (BACKEND ONLY - configure SMTP_* or RESEND_API_KEY in Render)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True
    resend_api_key: str = ""
    email_from: str = ""

    # Optional image verification
    image_verification_mode: str = "heuristic"
    image_match_confidence_threshold: float = 0.70

    # Gemini AI (BACKEND ONLY - never expose to frontend)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    ai_rate_limit_per_minute: int = 15
    ai_max_message_length: int = 1000

    # Worker settings
    worker_poll_interval_seconds: float = 2.0
    enable_embedded_worker: bool = False

    # Database RLS transaction context (enable after running 003_rls_transaction_context.sql)
    enforce_db_rls: bool = False

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]

    @property
    def supported_cities_list(self) -> List[str]:
        return [c.strip().lower() for c in self.supported_service_cities.split(",") if c.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

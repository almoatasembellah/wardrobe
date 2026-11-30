from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# The .env file lives at the repository root, shared with the frontend.
_ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DOLABA_", env_file=_ROOT_ENV, extra="ignore")

    env: str = "development"
    database_url: str = "postgresql+psycopg://dolaba:dolaba@127.0.0.1:5432/dolaba"
    # Migrations only (the table owner). Empty = use database_url. On the server the site runs
    # as a role that can read/write rows but not change tables (deploy/postgres/create_roles.sql).
    migration_database_url: str = ""
    redis_url: str = "redis://127.0.0.1:6379/0"
    meili_url: str = "http://localhost:7700"
    meili_master_key: str = ""
    cors_origins: str = "http://localhost:3100"
    # Public addresses (used in payment redirects and webhooks).
    site_url: str = "http://localhost:3100"
    api_public_url: str = "http://127.0.0.1:8000"
    # Outgoing email for forwarding orders to brands (leave host empty to disable).
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "Wardrobe <orders@wardrobe.example>"
    smtp_tls: bool = True
    # Nightly price & stock refresh thread (turn off in extra API processes and in tests).
    scheduler: bool = True
    collector_user_agent: str = "Wardrobe-Collector/0.1"
    # Let the server fetch private/loopback addresses (only for testing a store on your own
    # network). Keep False: staff-typed URLs must not reach internal services (SSRF).
    allow_private_fetch: bool = False

    # A price older than this is never presented as current (spec §9).
    price_stale_after_hours: int = 72
    # Extracted attributes below this confidence are flagged unverified (spec §7.2 stage 8).
    min_verified_confidence: float = 0.5

    # --- Admin authentication ---
    # Signs admin session tokens. MUST be set to a long random value outside development.
    secret_key: str = "dev-only-insecure-secret-change-me"
    admin_session_hours: int = 12
    # Send the session cookie only over HTTPS. Keep False for local http development.
    cookie_secure: bool = False

    # --- Visual search ---
    # open_clip model id. FashionSigLIP is trained on fashion product images.
    vision_model: str = "hf-hub:Marqo/marqo-fashionSigLIP"
    # Load the model when the API starts (False = load on first image search).
    vision_preload: bool = True
    max_upload_mb: int = 8
    # Only images with a documented usage basis are downloaded and embedded (spec §5.5 rule 8).
    embeddable_image_permissions: str = "brand_feed,brand_granted"
    # Public URL of files under backend/media (demo images; later, mirrored assets).
    media_url: str = "http://localhost:8000/media"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def embeddable_permission_list(self) -> list[str]:
        return [p.strip() for p in self.embeddable_image_permissions.split(",") if p.strip()]


def production_problems(s: Settings) -> list[str]:
    """Settings that are fine on a laptop but unsafe on the live site."""
    out: list[str] = []
    if s.secret_key.startswith("dev-only") or len(s.secret_key) < 32:
        out.append("DOLABA_SECRET_KEY must be a random value of at least 32 characters")
    if not s.cookie_secure:
        out.append("DOLABA_COOKIE_SECURE must be true (admin cookie over HTTPS only)")
    if s.allow_private_fetch:
        out.append("DOLABA_ALLOW_PRIVATE_FETCH must be false")
    for name, url in (
        ("DOLABA_SITE_URL", s.site_url),
        ("DOLABA_API_PUBLIC_URL", s.api_public_url),
        ("DOLABA_MEDIA_URL", s.media_url),
    ):
        if not url.startswith("https://"):
            out.append(f"{name} must be an https:// address")
    if any("localhost" in o or "127.0.0.1" in o or o == "*" for o in s.cors_origin_list):
        out.append("DOLABA_CORS_ORIGINS must list only the live site address")
    return out


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    if settings.env != "development" and settings.secret_key.startswith("dev-only"):
        raise RuntimeError("DOLABA_SECRET_KEY must be set outside development")
    if settings.env == "production" and (problems := production_problems(settings)):
        raise RuntimeError("Unsafe production settings:\n- " + "\n- ".join(problems))
    return settings

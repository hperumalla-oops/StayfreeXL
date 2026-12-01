"""Application settings. Every value has a safe default so the app starts with no .env."""
from __future__ import annotations

import secrets
from functools import lru_cache
from pathlib import Path

from pydantic import PrivateAttr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATABASE_URL = "postgresql://stayfree:stayfree@localhost:5432/stayfree"


def is_placeholder(value: str | None) -> bool:
    """Values copied unchanged from .env.example ("<openai-key>", "change-me") count as unset."""
    if value is None:
        return True
    v = value.strip()
    if not v:
        return True
    if "<" in v and ">" in v:
        return True
    return v.lower() in {"change-me", "changeme"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore", case_sensitive=False)

    APP_NAME: str = "Stayfree XL"
    PORT: int = 3000
    APP_SECRET: str = ""
    DATABASE_URL: str = DEFAULT_DATABASE_URL
    FALLBACK_DATABASE_URL: str = ""

    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    SUPABASE_JWT_SECRET: str = ""
    # "Continue as guest doctor": a shared demo account that works even when Supabase sign-in is on.
    GUEST_LOGIN: bool = True

    OPENAI_API_KEY: str = ""
    OPENAI_STT_MODEL: str = "gpt-4o-transcribe"
    OPENAI_STT_DETECT_MODEL: str = "whisper-1"
    OPENAI_LLM_MODEL: str = ""
    TTS_PROVIDER: str = "openai"
    OPENAI_TTS_MODEL: str = "gpt-4o-mini-tts"
    OPENAI_TTS_VOICE: str = "coral"
    OPENAI_TIMEOUT_S: float = 45.0

    SARVAM_API_KEY: str = ""
    SARVAM_TTS_MODEL: str = "bulbul:v3"
    STT_PROVIDER: str = "openai"
    PATIENT_STT_PROVIDER: str = ""
    INDIC_ASR_URL: str = ""
    INDIC_ASR_TOKEN: str = ""

    PROVIDER_MODE: str = "auto"  # auto | fake
    DEPLOY_TARGET: str = "docker"  # docker | vercel | local
    RUN_MIGRATIONS_ON_STARTUP: bool | None = None
    RUN_JOB_LOOP: bool | None = None
    CRON_SECRET: str = ""
    LOCAL_STORAGE_DIR: str = ""
    SPEAKER_MODEL_PATH: str = "models/speaker.onnx"
    # Where to fetch the model when the file is not bundled (Vercel: the function would exceed its size limit).
    SPEAKER_MODEL_URL: str = "https://raw.githubusercontent.com/hperumalla-oops/StayfreeXL/main/models/speaker.onnx"
    SPEAKER_MODEL_SHA256: str = "5ef208a9da1453335308a6b6f4e6dfbd7e183a38b604de0a57664f45d257fe94"
    SPEAKER_DOCTOR_THRESHOLD: float = 0.55
    SPEAKER_PATIENT_THRESHOLD: float = 0.35
    AUDIO_RETENTION_DAYS: int = 30
    ADMIN_EMAILS: str = ""

    WAKE_THRESHOLD: int = 80
    NO_SPEECH_PROB_MAX: float = 0.6
    LOG_LEVEL: str = "INFO"
    TIMEZONE: str = "Asia/Kolkata"

    _generated_secret: bool = PrivateAttr(default=False)

    @field_validator("RUN_MIGRATIONS_ON_STARTUP", "RUN_JOB_LOOP", mode="before")
    @classmethod
    def _empty_bool(cls, v):
        if isinstance(v, str) and v.strip() == "":
            return None
        return v

    # ---- derived values -------------------------------------------------
    def model_post_init(self, __context) -> None:  # noqa: D401
        if is_placeholder(self.DATABASE_URL):
            # e.g. .env copied from .env.example unchanged: use the local database instead.
            self.DATABASE_URL = self.FALLBACK_DATABASE_URL or DEFAULT_DATABASE_URL
        if is_placeholder(self.APP_SECRET):
            self._generated_secret = True
            self.APP_SECRET = secrets.token_urlsafe(32)
        else:
            self._generated_secret = False
        if not self.PATIENT_STT_PROVIDER.strip():
            self.PATIENT_STT_PROVIDER = self.STT_PROVIDER
        if not self.LOCAL_STORAGE_DIR.strip():
            self.LOCAL_STORAGE_DIR = "/tmp/stayfree" if self.is_vercel else str(_default_storage_dir())

    @property
    def generated_secret(self) -> bool:
        return self._generated_secret

    @property
    def is_vercel(self) -> bool:
        return self.DEPLOY_TARGET.lower() == "vercel"

    @property
    def run_migrations(self) -> bool:
        if self.RUN_MIGRATIONS_ON_STARTUP is None:
            return not self.is_vercel
        return self.RUN_MIGRATIONS_ON_STARTUP

    @property
    def run_job_loop(self) -> bool:
        if self.is_vercel:
            return False
        if self.RUN_JOB_LOOP is None:
            return True
        return self.RUN_JOB_LOOP

    @property
    def fake_only(self) -> bool:
        return self.PROVIDER_MODE.lower() == "fake"

    def key(self, name: str) -> str:
        """Return a key's value, or '' if it is missing or still a placeholder."""
        value = getattr(self, name, "")
        return "" if is_placeholder(value) else value.strip()

    @property
    def supabase_auth_enabled(self) -> bool:
        return bool(self.key("SUPABASE_URL") and self.key("SUPABASE_ANON_KEY"))

    @property
    def supabase_storage_enabled(self) -> bool:
        return bool(self.key("SUPABASE_URL") and self.key("SUPABASE_SERVICE_ROLE_KEY"))

    @property
    def admin_emails(self) -> set[str]:
        return {e.strip().lower() for e in self.ADMIN_EMAILS.split(",") if e.strip()}

    @property
    def speaker_model_file(self) -> Path:
        p = Path(self.SPEAKER_MODEL_PATH)
        return p if p.is_absolute() else ROOT_DIR / p


def _default_storage_dir() -> Path:
    data = Path("/data")
    if data.exists():
        return data
    return ROOT_DIR / ".data"


@lru_cache
def get_settings() -> Settings:
    return Settings()

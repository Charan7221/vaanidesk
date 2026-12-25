"""Application settings, loaded from environment variables / .env."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent


WEAK_PASSWORDS = frozenset({"change-me", "changeme", "admin", "password", "password123", "1234567890", "qwertyuiop",
                            "secret"})


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # --- General ---
    app_env: str = "development"
    log_level: str = "INFO"
    public_base_url: str = "http://localhost:8000"  # e.g. https://abc.ngrok.app (used for Twilio webhooks)
    business_config_path: str = str(ROOT_DIR / "config" / "business.yaml")
    database_url: str = "sqlite+aiosqlite:///./vaanidesk.db"

    # --- Dashboard auth (HTTP Basic) ---
    admin_user: str = "admin"  # platform super admin (all clinics)
    admin_password: str = "change-me"
    signup_enabled: bool = True  # clinics can create their own account on /signup
    signup_code: str = ""  # if set, /signup asks for this invitation code
    secret_key: str = ""  # signs login cookies; set a long random value in production

    # --- LLM (OpenAI) ---
    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    # Any OpenAI-compatible API works: leave empty for OpenAI, or e.g.
    #   Gemini: https://generativelanguage.googleapis.com/v1beta/openai/
    #   Groq:   https://api.groq.com/openai/v1
    openai_base_url: str = ""
    llm_temperature: float = 0.4
    llm_max_retry_wait_s: float = 6.0  # on rate limits (429), wait at most this long per retry
    # How much the model "thinks" before answering. Less = faster replies. Empty = provider default.
    # Gemini 3: minimal | low | medium | high.  OpenAI reasoning models: minimal | low | medium | high.
    llm_reasoning_effort: str = ""

    # --- Knowledge base (RAG over clinic documents) ---
    knowledge_dir: str = str(ROOT_DIR / "knowledge")
    # Embedding model on the same OpenAI-compatible API. "auto" picks one for the provider
    # (Gemini: gemini-embedding-001, OpenAI: text-embedding-3-small); "off" = keyword search only.
    embedding_model: str = "auto"
    rag_top_k: int = 3

    # Optional second LLM provider (free tier: 30 requests/min, 1M tokens/day). Used by evals for now.
    cerebras_api_key: str = ""
    cerebras_base_url: str = "https://api.cerebras.ai/v1"
    cerebras_model: str = "gpt-oss-120b"
    # "cerebras": if the main LLM is rate-limited or down, that reply goes to Cerebras (needs CEREBRAS_API_KEY).
    # "off": no backup. Default "auto" = cerebras when a key is set. Call content then reaches a second
    # provider: for real patients, check that provider's data terms first.
    llm_fallback: str = "auto"

    # --- Speech-to-text ---
    stt_provider: str = "sarvam"  # "sarvam" (auto-detects en/hi/te) or "deepgram"
    # "call" (default): listen for the call's language only. Audio evals over a phone line: Telugu errors
    # 30% -> 19%, English 9% -> 2%, fewer split turns, and no more Telugu heard as Kannada/Gujarati/Hindi.
    # "auto": detect the language of every utterance; better only for callers who switch language mid-call.
    stt_language: Literal["auto", "call"] = "call"
    sarvam_api_key: str = ""
    sarvam_stt_model: str = "saaras:v4"
    deepgram_api_key: str = ""
    deepgram_model: str = "nova-3"
    deepgram_language: str = "multi"  # "multi" = code-switching; or "en", "hi", "te"

    # --- Text-to-speech (Sarvam Bulbul) ---
    tts_mode: str = "stream"  # "stream" (WebSocket) or "rest" (one request per sentence)
    sarvam_tts_model: str = "bulbul:v3"
    sarvam_tts_speaker: str = "priya"
    sarvam_tts_pace: float = 1.05

    # --- Twilio ---
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_phone_number: str = ""  # E.164, e.g. +14155550123
    twilio_whatsapp_from: str = ""  # e.g. whatsapp:+14155238886 (optional)
    twilio_validate_signature: bool = True

    # --- WhatsApp Cloud API (Meta), an alternative to Twilio WhatsApp; cheaper in India ---
    meta_wa_token: str = ""  # permanent access token of the WhatsApp Business app
    meta_wa_phone_id: str = ""  # "Phone number ID" in WhatsApp Manager
    meta_wa_template: str = ""  # approved template with one body variable {{1}} (needed outside the 24-hour window)
    meta_wa_template_lang: str = "en"

    # --- Email (any SMTP server: Gmail app password, Zoho, SendGrid, Amazon SES, ...) ---
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""  # e.g. "Sunrise Clinic <appointments@sunriseclinic.in>"
    smtp_starttls: bool = True

    # --- Exotel (Indian phone numbers; see app/transports/exotel.py for the call flow) ---
    exotel_stream_secret: str = ""  # password in the Voicebot URL: wss://vaanidesk:<secret>@host/exotel/stream

    # --- Google Calendar (optional; local calendar is used if unset) ---
    google_service_account_file: str = ""
    google_service_account_json: str = ""  # alternative for cloud hosts: paste the whole JSON key here
    google_calendar_id: str = ""
    # Secret part of the calendar subscription link (derived from ADMIN_PASSWORD if empty)
    calendar_feed_token: str = ""

    # --- Browser demo protection (stops strangers burning your API credits) ---
    demo_access_code: str = ""  # if set, the web demo asks for this code
    max_concurrent_calls: int = 5

    # --- Conversation tuning ---
    end_of_turn_delay_ms: int = 350  # wait after final transcript before replying
    incomplete_turn_delay_ms: int = 1200  # ...longer if the caller stopped mid-sentence
    max_call_seconds: int = 600
    # --- Abuse limits for the public web chat (each conversation costs AI credits) ---
    chat_sessions_per_hour: int = 20  # new conversations per visitor address
    chat_concurrent_per_ip: int = 2
    chat_max_messages: int = 60  # typed messages per conversation
    chat_max_chars: int = 500  # per typed message

    @field_validator("database_url")
    @classmethod
    def _async_driver(cls, v: str) -> str:
        # Render/Railway give postgres:// URLs; SQLAlchemy async needs postgresql+asyncpg://
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+asyncpg://" + v[len(prefix):]
        return v

    @model_validator(mode="after")
    def _drop_placeholders(self) -> Settings:
        # Values copied unchanged from .env.example ("AC...", "sk-...", "+1...") are not real settings:
        # treat them as empty so the feature reports "not set up" instead of failing on every request.
        for name, value in list(self.__dict__.items()):
            if isinstance(value, str) and value.strip().endswith("..."):
                setattr(self, name, "")
        return self

    @property
    def is_production(self) -> bool:
        """APP_ENV=production, or running on Render (which sets RENDER=true)."""
        return self.app_env.lower() in ("production", "prod") or bool(os.environ.get("RENDER"))

    def production_problems(self) -> list[str]:
        """Settings that make a public server unsafe. In production the server refuses to start with any of them."""
        out = []
        if len(self.secret_key) < 32:
            out.append("SECRET_KEY must be a long random value (32+ characters): it signs every login. Generate one "
                       "with: python -c \"import secrets; print(secrets.token_urlsafe(48))\"")
        if self.admin_password.lower() in WEAK_PASSWORDS or len(self.admin_password) < 12:
            out.append("ADMIN_PASSWORD is the default or too short (use 12+ characters): it opens every clinic.")
        if self.twilio_enabled and not self.twilio_validate_signature:
            out.append("TWILIO_VALIDATE_SIGNATURE must be true: otherwise anyone can fake Twilio calls.")
        return out

    def config_warnings(self) -> list[str]:
        """Settings that are present but very likely wrong (shown at startup, in /health and check_setup)."""
        out = []
        if self.cerebras_api_key and (self.llm_fallback or "auto").lower() in ("auto", "cerebras") and self.is_production:
            out.append("LLM_FALLBACK is on: when the main LLM is rate-limited, call content goes to Cerebras. "
                       "Check their data terms before real patient calls, or set LLM_FALLBACK=off.")
        key, base = self.openai_api_key, self.openai_base_url
        if key and not base and not key.startswith("sk-"):
            out.append("OPENAI_API_KEY is not an OpenAI key (OpenAI keys start with 'sk-') but OPENAI_BASE_URL "
                       "is empty, so it is sent to OpenAI. For Gemini set OPENAI_BASE_URL="
                       "https://generativelanguage.googleapis.com/v1beta/openai/ and a gemini OPENAI_MODEL.")
        if base and "generativelanguage" in base and not self.openai_model.startswith("gemini"):
            out.append(f"OPENAI_BASE_URL points to Gemini but OPENAI_MODEL is {self.openai_model!r}; use a gemini model.")
        if self.is_production and base and "generativelanguage" in base:
            out.append("Patient data goes to Gemini: use a key from a billing-enabled (paid) Google Cloud project. "
                       "On the free tier Google may use what you send to improve its products.")
        if self.is_production and not self.exotel_stream_secret:
            out.append("EXOTEL_STREAM_SECRET is empty, so the Exotel stream is closed (set it to take Exotel calls).")
        if self.twilio_account_sid and not self.twilio_account_sid.startswith("AC"):
            out.append("TWILIO_ACCOUNT_SID should start with 'AC' (Twilio Console > Account info).")
        return out

    @model_validator(mode="after")
    def _fast_gemini(self) -> Settings:
        # Gemini 3 models think before answering unless told not to: 3-6 s of silence per reply on a call.
        if not self.llm_reasoning_effort and self.openai_model.startswith("gemini-3"):
            self.llm_reasoning_effort = "minimal"
        return self

    @model_validator(mode="after")
    def _hosted_url(self) -> Settings:
        # On Render the public URL is provided automatically.
        render_url = os.environ.get("RENDER_EXTERNAL_URL")
        if render_url and "localhost" in self.public_base_url:
            self.public_base_url = render_url
        return self

    @property
    def google_calendar_enabled(self) -> bool:
        return bool(self.google_calendar_id and (self.google_service_account_file or self.google_service_account_json))

    @property
    def resolved_embedding_model(self) -> str:
        from .knowledge.embeddings import default_embedding_model

        if self.embedding_model.lower() in ("off", "none", ""):
            return ""
        if self.embedding_model.lower() == "auto":
            return default_embedding_model(self.openai_base_url) if self.openai_api_key else ""
        return self.embedding_model

    @property
    def twilio_enabled(self) -> bool:
        return bool(self.twilio_account_sid and self.twilio_auth_token)

    def missing_keys(self) -> list[str]:
        """API keys required for live calls that are not configured."""
        missing = []
        if not self.openai_api_key:
            missing.append("OPENAI_API_KEY")
        if not self.sarvam_api_key:
            missing.append("SARVAM_API_KEY")
        if self.stt_provider == "deepgram" and not self.deepgram_api_key:
            missing.append("DEEPGRAM_API_KEY")
        return missing

    @property
    def public_ws_base(self) -> str:
        return self.public_base_url.replace("https://", "wss://").replace("http://", "ws://")


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""Application settings loaded exclusively from environment variables.

Every non-MVP feature sits behind a flag that defaults to ``False``. Production
startup refuses to boot with demo/mock configuration (see ``assert_production_safe``).
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

logger = logging.getLogger("placemate.config")

# Secrets that must never reach production unchanged.
INSECURE_SECRET_MARKERS = (
    "insecure-development-only-secret-change-me",
    "replace-me",
    "changeme",
    "change-me",
    "secret-change-me",
    "example",
)

# The single list of feature flags. Each entry maps a flag name to its field on
# Settings (the lower-case name) and its documented default. ``feature_flags`` is
# derived from this, so adding a flag here is the only step needed and the table
# can never disagree with ``flag()``.
FLAG_DEFAULTS: dict[str, bool] = {
    # Phase 1 launch track
    "INTEGRITY_ENABLED": False,
    "ANALYTICS_ENABLED": False,
    "STUDY_ENABLED": False,
    "OCR_FALLBACK_ENABLED": True,
    "SIGNUP_ENABLED": True,
    # Phase 2
    "I18N_ENABLED": False,
    "TRACKS_ENABLED": False,
    "ROADMAP_ENABLED": False,
    "HUMAN_MOCK_ENABLED": False,
    "MENTOR_REVIEW_ENABLED": False,
    "PEER_ROUNDS_ENABLED": False,
    "LIVE_SESSIONS_ENABLED": False,
    "VOICE_ENABLED": False,
    "APTITUDE_ENABLED": False,
    "CODING_TESTS_ENABLED": False,
    "GD_ENABLED": False,
    "ASSESSMENT_MODE_ENABLED": False,
    "INTEGRITY_SIGNALS_ENABLED": False,
    "INTERVIEW_PLAN_ENABLED": False,
    # Phase B — the differentiator. Each slice ships dark.
    "PROJECT_INTERVIEW_ENABLED": False,
    "INTERVIEW_PROBING_ENABLED": False,
    "INTERVIEW_PER_QUESTION_SCORES": False,
    "HR_DEPTH_ENABLED": False,
    # Content/execution switches that were previously invisible in /config.
    "CONTENT_GATE_ENABLED": True,
    "JUDGE0_ENABLED": False,
}

FLAG_NAMES: tuple[str, ...] = tuple(FLAG_DEFAULTS)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "PlaceMate API"
    env: str = "development"
    debug: bool = False
    demo_mode: bool = False
    policy_version: str = "2026-01"
    api_version: str = "1.1.0"

    # URLs
    frontend_url: str = "http://localhost:3000"
    api_public_url: str = "http://localhost:8000"
    cors_origins: str = (
    "http://localhost:3000,"
    "http://127.0.0.1:3000,"
    "http://172.22.192.1:3000"
                           )
    # Data stores
    database_url: str = "sqlite:///./placemate.db"
    redis_url: str = "redis://localhost:6379/0"

    # Auth
    jwt_secret: str = Field(
        default="insecure-development-only-secret-change-me",
        min_length=16,
    )
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    auth_google_client_id: str = ""
    auth_google_client_secret: str = ""
    # Production requires strong login (TOTP) for officer/admin accounts.
    require_admin_mfa_in_production: bool = True

    # LLM (provider agnostic — see services/llm/client.py for resolution order)
    llm_provider: str = "mock"
    llm_api_key: str = ""
    google_application_credentials: str = ""
    google_cloud_project: str = ""
    google_cloud_location: str = "us-central1"
    gemini_api_key: str = ""
    llm_model_cheap: str = "gemini-2.0-flash-001"
    llm_model_scoring: str = "gemini-2.5-pro"
    llm_embedding_model: str = "text-embedding-004"
    llm_base_url: str = "https://api.openai.com/v1"
    embedding_dim: int = 768
    scoring_samples: int = 3
    scoring_max_retries: int = 2
    scoring_temperature: float = 0.2
    scoring_variance_threshold: float = 15.0
    mock_llm_hallucinate: bool = False
    # Vertex/LLM resilience (production launch L7A)
    llm_timeout_seconds: int = 90
    llm_max_retries: int = 3
    llm_retry_backoff_seconds: float = 1.5
    llm_circuit_breaker_failures: int = 5
    llm_circuit_breaker_cooldown_seconds: int = 60
    # Application-level hard spending cap (never rely on cloud budget alerts alone)
    daily_spend_cap_usd: float = 25.0
    second_judge_sample_rate: float = 0.0

    # Voice (Phase 2E)
    stt_provider: str = "mock"
    tts_provider: str = "mock"
    google_stt_language: str = "en-IN"
    google_tts_voice: str = "en-IN-Wavenet-A"
    voice_monthly_minutes: int = 60
    voice_max_utterance_seconds: int = 180

    # Storage
    storage_backend: str = "local"
    storage_endpoint: str = "http://localhost:9000"
    storage_bucket: str = "placemate-resumes"
    storage_key: str = ""
    storage_secret: str = ""
    storage_region: str = "auto"
    storage_secure: bool = False
    storage_local_dir: str = "./storage/uploads"
    audio_local_dir: str = "./storage/audio"

    # Email / notifications (mock by default)
    email_provider: str = "mock"
    email_from: str = "no-reply@placemate.local"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""

    # Meetings (Phase 2D)
    meeting_provider: str = "external_link"
    meeting_external_url_template: str = ""

    # Limits
    max_upload_mb: int = 5
    per_user_monthly_budget: float = 1.50
    per_college_monthly_budget: float = 250.0
    rate_limit_default: str = "120/minute"
    rate_limit_auth: str = "10/minute"
    rate_limit_upload: str = "10/minute"
    rate_limit_analysis: str = "12/minute"
    rate_limit_interview: str = "10/minute"
    rate_limit_ai: str = "20/minute"
    rate_limit_code_run: str = "6/minute"
    rate_limit_voice: str = "30/minute"
    rate_limit_storage_uri: str = "memory://"
    interview_max_tokens: int = 12_000
    interview_question_seconds: int = 300
    # Score a finished interview on the ARQ queue instead of inside the WebSocket
    # request. On by default: a slow LLM must not hold the socket open. Set to
    # false only for an environment with no Redis at all (local demo), where the
    # synchronous path is then used deliberately.
    scoring_async_enabled: bool = True
    scoring_async_timeout_seconds: float = 2.0

    # Aggregation safety (production launch L3)
    min_group_size: int = 10
    min_group_size_configured: bool = False

    # Integrity (production launch L2 + Phase 2F2)
    integrity_max_tab_hidden: int = 3
    integrity_max_paste_chars: int = 600

    # Observability
    sentry_dsn: str = ""
    posthog_key: str = ""
    posthog_host: str = "https://us.i.posthog.com"
    log_level: str = "INFO"

    # --- feature flags: all off by default until the slice passes -------------
    # The explicit booleans below are the ONLY source of truth. The ``feature_flags``
    # name table is derived from them in ``_defaults`` so the two can never disagree
    # (a flag that /config reports as on while ``flag()`` says off is a false kill
    # switch). ``FLAG_DEFAULTS`` keeps the documented default for each name.
    feature_flags: dict[str, bool] = Field(default_factory=dict)

    # Explicit flags (env-friendly booleans) — single source of truth.
    integrity_enabled: bool = False
    analytics_enabled: bool = False
    study_enabled: bool = False
    ocr_fallback_enabled: bool = True
    signup_enabled: bool = True
    i18n_enabled: bool = False
    tracks_enabled: bool = False
    roadmap_enabled: bool = False
    human_mock_enabled: bool = False
    mentor_review_enabled: bool = False
    peer_rounds_enabled: bool = False
    live_sessions_enabled: bool = False
    voice_enabled: bool = False
    aptitude_enabled: bool = False
    coding_tests_enabled: bool = False
    gd_enabled: bool = False
    assessment_mode_enabled: bool = False
    integrity_signals_enabled: bool = False
    interview_plan_enabled: bool = False
    # Phase B2: structured project evidence + project-scoped interviews.
    project_interview_enabled: bool = False
    # Phase B3: substance-based adaptive probing (classify the answer, then decide).
    interview_probing_enabled: bool = False
    # Phase B4: per-question coaching on the feedback screen. Off = no extra model
    # calls and no interview_question_scores rows. Never affects the scored result.
    # Named *_enabled like every other flag: the flag-integrity test (and /config)
    # enumerate flags by that suffix, so a flag named otherwise would be invisible to
    # the kill-switch table while still being a real switch.
    interview_per_question_scores: bool = False
    # Phase B5: competency-based HR depth (distinct competency per HR slot, STAR probing,
    # answer library). Off = the pre-B5 single hr_behavioural section.
    hr_depth_enabled: bool = False

    # Calibration / content gate
    calibration_passed: bool = False
    content_gate_enabled: bool = True
    kill_switch_llm: bool = False
    kill_switch_uploads: bool = False
    kill_switch_signup: bool = False

    # Code sandbox (Phase 2F)
    judge0_url: str = "http://judge0:2358"
    judge0_enabled: bool = False
    code_max_bytes: int = 60_000
    code_run_timeout_seconds: int = 20

    @property
    def flag_defaults(self) -> dict[str, bool]:
        return dict(self.feature_flags)

    def flag(self, name: str) -> bool:
        """Resolve a feature flag from the explicit boolean attribute.

        Each flag exists as a real ``bool`` field so an operator can flip it at
        runtime (kill switch) and the value is read on every request. Since
        ``_defaults`` derives ``feature_flags`` from these same fields, the two
        cannot disagree, so the attribute is authoritative.
        """
        attr = name.lower()
        if attr in type(self).model_fields:
            return bool(getattr(self, attr))
        return bool(self.feature_flags.get(name.upper(), False))
        if name.upper() in self.feature_flags:
            return bool(self.feature_flags[name.upper()])
        return False

    @property
    def allowed_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @property
    def resolved_database_url(self) -> str:
        """Anchor relative SQLite paths at the project root.

        A CLI script started from ``placemate/`` and the API started from
        ``placemate/backend/`` must both find the same database file. A path is
        anchored at the working directory only when it already exists there, so
        an explicit ``./backend/placemate.db`` keeps working.
        """
        url = self.database_url
        prefix = "sqlite:///"
        if not url.startswith(prefix):
            return url
        raw = url[len(prefix) :]
        if not raw or raw == ":memory:" or Path(raw).is_absolute():
            return url
        cwd_candidate = Path.cwd() / raw
        if cwd_candidate.exists():
            return prefix + str(cwd_candidate.resolve()).replace("\\", "/")
        return prefix + str((PROJECT_ROOT / raw).resolve()).replace("\\", "/")

    @property
    def is_production(self) -> bool:
        return self.env.lower() in {"production", "prod"}

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def provider_chain(self) -> list[str]:
        """Ordered candidates; the first with usable credentials is selected."""
        return [p.strip().lower() for p in self.llm_provider.split("|") if p.strip()]

    @property
    def effective_llm_provider(self) -> str:
        return select_provider(self)

    @field_validator("debug", "demo_mode", mode="before")
    @classmethod
    def _lenient_bool(cls, value: object) -> object:
        """Hosting platforms sometimes set DEBUG=release/debug off; do not crash on it."""
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in {"release", "off", "no", "n", "0", "false", "disabled", ""}:
                return False
            if lowered in {"on", "yes", "y", "1", "true", "debug", "enabled"}:
                return True
        return value

    @model_validator(mode="after")
    def _defaults(self) -> Settings:
        # Derive the flag name table from the declared booleans so ``flag()`` and
        # ``/config`` can never disagree. Reading ``FEATURE_FLAGS``/an upper-case
        # env name is still supported for backwards compatibility: an explicitly
        # set boolean wins, otherwise the env-provided dict value is adopted into
        # the boolean so there is one value afterwards.
        incoming = dict(self.feature_flags or {})
        derived: dict[str, bool] = {}
        for name in FLAG_NAMES:
            attr = name.lower()
            if attr in self.model_fields_set:
                derived[name] = bool(getattr(self, attr))
            elif name in incoming:
                derived[name] = bool(incoming[name])
                # Adopt the env value into the single source of truth.
                object.__setattr__(self, attr, derived[name])
            else:
                derived[name] = bool(FLAG_DEFAULTS.get(name, False))
        self.feature_flags = derived
        return self


def _credentials_for(provider: str, settings: Settings) -> bool:
    if provider == "mock":
        return True
    if provider in {"vertex", "gemini-vertex"}:
        return bool(settings.google_cloud_project)
    if provider in {"gemini", "google", "gemini-api", "google-ai-studio"}:
        return bool(settings.gemini_api_key or settings.llm_api_key)
    if provider in {"openai", "openai-compatible", "groq", "together", "ollama", "mistral"}:
        return bool(settings.llm_base_url)
    return False


def select_provider(settings: Settings) -> str:
    """Pick the first provider in ``LLM_PROVIDER`` that has working credentials.

    Supports chains such as ``gemini|vertex|mock`` so a deployment can use a
    Gemini API key in development and workload identity in production without
    changing code. If nothing is configured, the mock keeps the app honest and
    the production guard refuses to start.
    """
    for candidate in settings.provider_chain:
        if candidate.startswith("mock"):
            continue
        if _credentials_for(candidate, settings):
            return candidate
    return "mock"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


class ProductionConfigError(RuntimeError):
    """Raised when production startup detects an unsafe configuration."""


def production_violations(settings: Settings = settings) -> list[str]:
    """Return every reason this configuration must not run in production."""
    problems: list[str] = []
    if not settings.is_production:
        # Non-production is always allowed, but still report what would fail.
        pass
    secret = settings.jwt_secret or ""
    if len(secret) < 32 or any(m in secret.lower() for m in INSECURE_SECRET_MARKERS):
        problems.append("JWT_SECRET is a default or placeholder value")
    # Secrets that are only used by an optional integration are checked when
    # that integration is switched on. An unused empty value is not unsafe.
    checks = [
        (
            "AUTH_GOOGLE_CLIENT_SECRET",
            settings.auth_google_client_secret,
            bool(settings.auth_google_client_id),
        )
    ]
    if settings.storage_backend == "s3":
        checks.append(("STORAGE_SECRET", settings.storage_secret, True))
    if settings.effective_llm_provider in {
        "openai",
        "openai-compatible",
        "groq",
        "together",
        "mistral",
    }:
        checks.append(("LLM_API_KEY", settings.llm_api_key, True))
    if settings.effective_llm_provider in {"gemini", "google", "gemini-api", "google-ai-studio"}:
        checks.append(("GEMINI_API_KEY", settings.gemini_api_key, True))
    if settings.email_provider == "smtp":
        checks.append(("SMTP_PASSWORD", settings.smtp_password, True))
    for label, value, active in checks:
        if not active:
            continue
        if not value or any(m in value.lower() for m in INSECURE_SECRET_MARKERS):
            problems.append(f"{label} is missing or a placeholder value")
    if settings.effective_llm_provider == "mock":
        problems.append("LLM_PROVIDER resolves to the mock provider")
    if settings.demo_mode:
        problems.append("DEMO_MODE is enabled")
    if settings.debug:
        problems.append("DEBUG is enabled")
    if settings.storage_backend == "s3" and not settings.storage_key:
        problems.append("STORAGE_BACKEND=s3 without real credentials")
    origins = settings.allowed_origins
    if not origins or any(o.strip() == "*" for o in origins):
        problems.append("CORS_ORIGINS is empty or a wildcard")
    if any(o.startswith("http://localhost") for o in origins):
        problems.append("CORS_ORIGINS contains a localhost origin")
    if not settings.api_public_url.startswith("https"):
        problems.append("API_PUBLIC_URL must use https in production")
    if settings.rate_limit_storage_uri == "memory://":
        problems.append("RATE_LIMIT_STORAGE_URI must be shared storage (Redis) in production")
    return problems


def assert_production_safe(settings: Settings = settings) -> None:
    """Fail closed: refuse to start production with demo/mock configuration."""
    if not settings.is_production:
        return
    problems = production_violations(settings)
    if problems:
        joined = "; ".join(problems)
        raise ProductionConfigError(f"Refusing to start in production: {joined}")

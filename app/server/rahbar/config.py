"""The only credential loader. Never log environment values or validation inputs."""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote, urlsplit

from dotenv import dotenv_values


@dataclass(frozen=True)
class SupabaseSettings:
    database_url: str = field(repr=False)
    url: str = field(default="", repr=False)
    secret_key: str = field(default="", repr=False)


def load_supabase_settings(root: Path) -> SupabaseSettings:
    """Load migration credentials centrally; never expose values in errors or logs."""
    values = {**dotenv_values(root / ".env"), **dotenv_values(root / ".env.local"),
              **os.environ}

    def first(*names: str) -> str:
        return next((str(values[name]).strip() for name in names if values.get(name)), "")

    database_url = first("RAHBAR_DATABASE_URL", "DATABASE_URL", "SUPABASE_DB_URL",
                         "POSTGRES_URL", "DIRECT_URL", "POSTGRES_URL_NON_POOLING")
    password = first("SUPABASE_DB_PASSWORD", "DATABASE_PASSWORD", "DB_PASSWORD",
                     "POSTGRES_PASSWORD")
    url = first("SUPABASE_URL", "NEXT_PUBLIC_SUPABASE_URL", "VITE_SUPABASE_URL")
    if not database_url and password:
        host = urlsplit(url).hostname or ""
        if re.fullmatch(r"[a-z0-9]+\.supabase\.co", host):
            database_url = f"postgresql://postgres:{quote(password, safe='')}@db.{host}:5432/postgres"
    for placeholder in ("[YOUR-PASSWORD]", "[YOUR_PASSWORD]", "<PASSWORD>"):
        if placeholder in database_url and password:
            database_url = database_url.replace(placeholder, quote(password, safe=""))
    if database_url and not database_url.startswith(("postgresql://", "postgres://")):
        raise ValueError("Expected a PostgreSQL connection URI in DATABASE_URL")
    return SupabaseSettings(database_url=database_url,
        url=url,
        secret_key=first("SUPABASE_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_SERVICE_KEY"))


@dataclass(frozen=True)
class Settings:
    api_key: str = field(repr=False)
    voice_id: str
    gemini_api_key: str = field(default="", repr=False)
    gemini_model: str = "gemini-2.5-flash"
    answer_mode: str = "dummy"
    stt_model: str = "scribe_v2"
    tts_model: str = "eleven_v3"
    timeout_seconds: float = 45.0
    max_audio_bytes: int = 960_044  # thirty seconds of PCM16 mono at 16 kHz + WAV header


def load_settings(env_file: Path = Path(".env")) -> Settings:
    values = {**dotenv_values(env_file), **os.environ}
    key = values.get("RAHBAR_ELEVENLABS_API_KEY") or values.get("ELEVENLABS_API_KEY")
    voice = values.get("RAHBAR_ELEVENLABS_VOICE_ID") or values.get("ELEVENLABS_VOICE_ID") or "JBFqnCBsd6RMkjVDRZzb"
    if not key or not key.strip():
        raise ValueError("Missing RAHBAR_ELEVENLABS_API_KEY (or ELEVENLABS_API_KEY)")
    if not voice or not voice.strip():
        raise ValueError("Missing RAHBAR_ELEVENLABS_VOICE_ID (or ELEVENLABS_VOICE_ID)")
    # Voice IDs are URL path segments, never URLs or arbitrary paths.
    if not voice.isalnum():
        raise ValueError("Invalid ElevenLabs voice ID")
    mode = values.get("RAHBAR_ANSWER_MODE") or "dummy"
    if mode not in {"dummy", "gemini"}:
        raise ValueError("RAHBAR_ANSWER_MODE must be dummy or gemini")
    gemini_key = (values.get("RAHBAR_GEMINI_API_KEY") or values.get("GEMINI_API_KEY")
                  or values.get("GOOGLE_API_KEY") or "")
    if mode == "gemini" and not gemini_key.strip():
        raise ValueError("Missing GEMINI_API_KEY for Gemini mode")
    model = values.get("RAHBAR_GEMINI_MODEL") or "gemini-2.5-flash"
    if not all(c.isalnum() or c in "-._" for c in model):
        raise ValueError("Invalid Gemini model ID")
    return Settings(api_key=key.strip(), voice_id=voice, gemini_api_key=gemini_key.strip(),
                    gemini_model=model, answer_mode=mode)


# Local planning limits (requests per minute, requests per Pacific day).
# The project may have lower limits. Provider quota responses take precedence.
COURSE_MODEL_LIMITS = {
    "gemini-3.5-flash-lite": (15, 500),
    "gemini-3.1-flash-lite": (15, 500),
    "gemini-3.6-flash": (5, 20),
}


@dataclass(frozen=True)
class RetrievalSettings:
    gemini_api_key: str = field(repr=False)
    models: tuple[str, ...] = tuple(COURSE_MODEL_LIMITS)
    judge_models: tuple[str, ...] = ("gemini-2.5-pro", "gemini-2.5-flash")


def load_retrieval_settings(root: Path) -> RetrievalSettings:
    """Text retrieval does not require STT/TTS credentials. Never print loaded values."""
    values = {**dotenv_values(root / '.env'), **dotenv_values(root / '.env.local'), **os.environ}
    key = (values.get('RAHBAR_GEMINI_API_KEY') or values.get('GEMINI_API_KEY')
           or values.get('GOOGLE_API_KEY') or '').strip()
    models = tuple(part.strip() for part in
                   (values.get('RAHBAR_RAG_MODELS') or
                    ','.join(COURSE_MODEL_LIMITS)).split(','))
    if not key:
        raise ValueError('Missing Gemini API key for text RAG')
    if not models or any(not re.fullmatch(r'[a-zA-Z0-9._-]+', model) for model in models):
        raise ValueError('Invalid RAHBAR_RAG_MODELS')
    judge_models = tuple(part.strip() for part in
                         (values.get('RAHBAR_RAG_JUDGE_MODELS') or
                          'gemini-2.5-pro,gemini-2.5-flash').split(','))
    if any(not re.fullmatch(r'[a-zA-Z0-9._-]+', model) for model in judge_models):
        raise ValueError('Invalid RAHBAR_RAG_JUDGE_MODELS')
    return RetrievalSettings(gemini_api_key=key, models=models, judge_models=judge_models)


@dataclass(frozen=True)
class QdrantSettings:
    url: str = field(default='', repr=False)
    api_key: str = field(default='', repr=False)


def load_qdrant_settings(root: Path, url_override: str | None = None) -> QdrantSettings:
    """Remote keys are only sent to their configured URL, never an arbitrary override."""
    values = {**dotenv_values(root / '.env'), **dotenv_values(root / '.env.local'), **os.environ}
    url = str(values.get('RAHBAR_QDRANT_URL') or values.get('QDRANT_URL') or '').strip()
    key = str(values.get('RAHBAR_QDRANT_API_KEY') or values.get('QDRANT_API_KEY') or '').strip()
    if url_override:
        if key and url_override.rstrip('/') != url.rstrip('/'):
            raise ValueError('Qdrant URL override does not match the configured credential host')
        url = url_override
    if key and not url:
        raise ValueError('Qdrant API key requires its configured URL')
    if url:
        parsed = urlsplit(url)
        if (parsed.scheme not in {'http', 'https'} or not parsed.hostname
                or parsed.username or parsed.password or parsed.query or parsed.fragment):
            raise ValueError('Invalid Qdrant endpoint')
        if key and parsed.scheme != 'https':
            raise ValueError('Authenticated Qdrant requests require HTTPS')
    return QdrantSettings(url=url, api_key=key)


@dataclass(frozen=True)
class EmbeddingSettings:
    url: str = field(repr=False)
    key: str = field(repr=False)
    cloudflare: bool = False


def load_embedding_settings(root: Path) -> EmbeddingSettings:
    values = {**dotenv_values(root / ".env"), **dotenv_values(root / ".env.local"), **os.environ}
    url = str(values.get("RAHBAR_EMBEDDING_URL") or "").strip().rstrip("/")
    key = str(values.get("RAHBAR_EMBEDDING_KEY") or "")
    if not url and not key:
        account = str(values.get("CLOUDFLARE_ACCOUNT_ID") or "").strip()
        token = str(values.get("CLOUDFLARE_API_TOKEN") or "").strip()
        if not re.fullmatch(r"[0-9a-f]{32}", account) or not re.fullmatch(r"[!-~]+", token):
            raise ValueError("Course mode requires CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN")
        endpoint = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/embeddings"
        return EmbeddingSettings(endpoint, token, cloudflare=True)
    parsed = urlsplit(url)
    local = parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "::1", "localhost"}
    if ((parsed.scheme != "https" and not local) or not parsed.hostname or parsed.path
            or parsed.username is not None or parsed.query or parsed.fragment or "\\" in url
            or parsed.port == 0 or any(c.isspace() for c in url)):
        raise ValueError("Set RAHBAR_EMBEDDING_URL to the HTTPS origin of the encoder")
    if len(key) < 32 or not key.isascii() or not key.isprintable() or key != key.strip():
        raise ValueError("Invalid RAHBAR_EMBEDDING_KEY")
    return EmbeddingSettings(url, key)

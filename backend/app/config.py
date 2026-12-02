"""Environment settings (see ARCHITECTURE.md §3 and `.env.example`).

`get_settings()` re-reads the environment on every call, so tests can flip
`MOCK_AI` / `DATA_DIR` with `monkeypatch.setenv` without reloading modules.

Example:
    >>> from app.config import get_settings
    >>> get_settings().fuzzy_threshold
    88
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
SAMPLES_DIR = REPO_ROOT / "samples"

# .env lives in the repo root. Real environment variables win over the file.
load_dotenv(REPO_ROOT / ".env", override=False)


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _int(value: str | None, default: int) -> int:
    try:
        return int(value) if value not in (None, "") else default
    except ValueError:
        return default


def _path(value: str | None, default: str) -> Path:
    """Relative paths are resolved against the repo root, not the cwd,
    so `DATA_DIR=backend/data` works from both `./` and `./backend`."""
    p = Path(value or default)
    return p if p.is_absolute() else (REPO_ROOT / p).resolve()


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    anthropic_api_key: str
    anthropic_model: str
    gemini_api_key: str
    gemini_model: str
    mock_ai: bool
    fuzzy_threshold: int
    render_dpi: int
    data_dir: Path

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    @property
    def llm_cache_dir(self) -> Path:
        return self.data_dir / "llm_cache"

    @property
    def has_llm_key(self) -> bool:
        if self.llm_provider == "gemini":
            return bool(self.gemini_api_key)
        return bool(self.anthropic_api_key)


def get_settings() -> Settings:
    env = os.environ.get
    return Settings(
        llm_provider=(env("LLM_PROVIDER") or "anthropic").strip().lower(),
        anthropic_api_key=env("ANTHROPIC_API_KEY", ""),
        anthropic_model=env("ANTHROPIC_MODEL") or "claude-sonnet-5-5",
        gemini_api_key=env("GEMINI_API_KEY", ""),
        gemini_model=env("GEMINI_MODEL", ""),
        mock_ai=_bool(env("MOCK_AI")),
        fuzzy_threshold=_int(env("FUZZY_THRESHOLD"), 88),
        render_dpi=_int(env("RENDER_DPI"), 150),
        data_dir=_path(env("DATA_DIR"), "backend/data"),
    )

"""Shared pytest fixtures for the whole backend suite (owner: Ayush, P1).

- Offline by default: every test runs with MOCK_AI=1, except tests marked
  `@pytest.mark.llm`, which run with MOCK_AI=0 and are skipped when no API key is set.
- Fixtures: sample_pdf, sample_spec, sample_email, email_variants, answer_key,
  client (FastAPI TestClient, temp DATA_DIR), mock_ai, sample_artwork, repo_root.
  Sample-file fixtures skip the test (not fail) when the file is not in samples/ yet.

Example:
    def test_demo(client):
        assert client.post("/api/demo").status_code == 200
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
SAMPLES_DIR = REPO_ROOT / "samples"
EVAL_DIR = REPO_ROOT / "eval"
SAMPLE_ARTWORK_JSON = BACKEND_DIR / "app" / "parsing" / "sample_artwork.json"
VARIANT_NAMES = ("missing_info", "conflict", "extra_change", "irrelevant")

# Set before any app module reads the environment (real env vars win over .env).
os.environ["MOCK_AI"] = "1"
for p in (str(BACKEND_DIR), str(EVAL_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)


def _has_llm_key() -> bool:
    from app.config import get_settings
    return get_settings().has_llm_key


def pytest_collection_modifyitems(config, items):
    if _has_llm_key():
        return
    skip = pytest.mark.skip(reason="no LLM API key (set ANTHROPIC_API_KEY or GEMINI_API_KEY)")
    for item in items:
        if "llm" in item.keywords:
            item.add_marker(skip)


@pytest.fixture(autouse=True)
def _mock_ai_switch(request, monkeypatch):
    """MOCK_AI=1 for offline tests, MOCK_AI=0 for @pytest.mark.llm tests."""
    monkeypatch.setenv("MOCK_AI", "0" if request.node.get_closest_marker("llm") else "1")


@pytest.fixture()
def mock_ai(monkeypatch) -> bool:
    """Explicitly request offline AI (already the default for non-llm tests)."""
    monkeypatch.setenv("MOCK_AI", "1")
    return True


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return REPO_ROOT


def _sample(name: str) -> Path:
    path = SAMPLES_DIR / name
    if not path.exists():
        pytest.skip(f"samples/{name} not present yet (download it from the HackerEarth page)")
    return path


@pytest.fixture(scope="session")
def sample_pdf() -> Path:
    return _sample("artwork_480g.pdf")


@pytest.fixture(scope="session")
def sample_spec() -> Path:
    return _sample("spec_sheet.xlsx")


@pytest.fixture(scope="session")
def sample_email() -> str:
    return _sample("email.txt").read_text(encoding="utf-8")


@pytest.fixture(scope="session")
def email_variants() -> dict[str, str]:
    """{'missing_info': text, 'conflict': text, 'extra_change': text, 'irrelevant': text}"""
    folder = SAMPLES_DIR / "email_variants"
    return {n: (folder / f"{n}.txt").read_text(encoding="utf-8")
            for n in VARIANT_NAMES if (folder / f"{n}.txt").exists()}


@pytest.fixture(scope="session")
def answer_key() -> dict:
    return json.loads((EVAL_DIR / "answer_key.json").read_text(encoding="utf-8"))


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """FastAPI TestClient with an isolated DATA_DIR and an empty job store."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app.store import store

    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    store.clear()
    with TestClient(app) as c:
        yield c
    store.clear()


@pytest.fixture(scope="session")
def sample_artwork():
    """Real parse of the sample (made by Rahul in P2). Skips until it exists."""
    if not SAMPLE_ARTWORK_JSON.exists():
        pytest.skip("app/parsing/sample_artwork.json not generated yet (P2)")
    from app.schemas import ArtworkModel
    return ArtworkModel.model_validate_json(SAMPLE_ARTWORK_JSON.read_text(encoding="utf-8"))

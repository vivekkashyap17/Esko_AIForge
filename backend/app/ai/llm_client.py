"""The only door to the LLM (ARCHITECTURE.md §7). Pluggable provider (Anthropic | Gemini),
JSON-only answers validated with Pydantic, re-ask on invalid output, disk cache, logging.

- `call_json(system, user, schema)` → validated object (a model instance or a list of them).
- `call_vision_json(system, user, image_paths, schema)` → same, with page images attached.
- Cache: `<DATA_DIR>/llm_cache/<sha256>.json`, keyed by provider + model + prompt + images +
  schema. Set `LLM_NO_CACHE=1` to bypass it (stability tests).
- `MOCK_AI=1` → never calls a provider: raises `LLMUnavailable`. Every ai/* function then
  uses its fixture from `ai/mocks.py`.
- A busy / rate-limited provider (HTTP 408/429/5xx, network errors) is retried 3 times, waiting
  2 s, 5 s, 10 s (BUG-20: Gemini answered 503 to ~1 call in 4). Other errors (404 model, bad key) fail at once.

Example:
    >>> from app.ai.llm_client import call_json, load_prompt
    >>> changes = call_json(load_prompt("email_extractor"), "1. ...", list[RawChange])
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import logging
import os
import re
import time
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter, ValidationError

from ..config import get_settings

log = logging.getLogger(__name__)
PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"
MAX_IMAGE_SIDE = 1568            # long side in px sent to the vision model
MAX_TOKENS = 16000
RETRY_WAITS = (2.0, 5.0, 10.0)   # seconds before retry 1, 2, 3 of a busy provider
_TRANSIENT_CODES = {408, 429, 500, 502, 503, 504, 529}
_TRANSIENT_TEXT = re.compile(r"\b(408|429|500|502|503|504|529)\b|UNAVAILABLE|RESOURCE_EXHAUSTED|overloaded|"
                             r"high demand|rate.?limit|timed? ?out|timeout|connect|temporar", re.I)
_sleep = time.sleep              # tests replace it


class LLMError(RuntimeError):
    """The LLM answered, but never with valid JSON for the schema."""


class LLMUnavailable(LLMError):
    """No LLM can be called (MOCK_AI=1, no key, provider/network error)."""


def load_prompt(name: str) -> str:
    """Text of `ai/prompts/<name>.md`."""
    path = PROMPTS_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"prompt '{name}' not found in {PROMPTS_DIR}")
    return path.read_text(encoding="utf-8")


# ---------- JSON parsing ----------
_FENCE = re.compile(r"```(?:json)?\s*(.*?)```", re.S)


def extract_json(text: str) -> Any:
    """Parse the JSON in an LLM reply (tolerates ```json fences and text around it)."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("empty reply")
    m = _FENCE.search(text)
    body = (m.group(1) if m else text).strip()
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        starts = [i for i in (body.find("{"), body.find("[")) if i >= 0]
        if not starts:
            raise
        start = min(starts)
        end = max(body.rfind("}"), body.rfind("]"))
        return json.loads(body[start:end + 1])


def _adapter(schema) -> TypeAdapter:
    return TypeAdapter(schema)


def _schema_text(schema) -> str:
    try:
        return json.dumps(_adapter(schema).json_schema(), separators=(",", ":"))
    except Exception:  # pragma: no cover - exotic schema
        return str(schema)


# ---------- images ----------
def _image_payload(path: str) -> tuple[str, str]:
    """(media_type, base64) of an image, shrunk so the long side ≤ MAX_IMAGE_SIDE."""
    from PIL import Image

    with Image.open(path) as im:
        im = im.convert("RGB")
        scale = MAX_IMAGE_SIDE / max(im.size)
        if scale < 1:
            im = im.resize((round(im.width * scale), round(im.height * scale)))
        buf = io.BytesIO()
        im.save(buf, format="PNG", optimize=True)
    return "image/png", base64.b64encode(buf.getvalue()).decode("ascii")


# ---------- providers ----------
def _call_anthropic(s, system: str, user: str, images: list[str], temperature: float) -> tuple[str, dict]:
    import anthropic

    content: list[dict] = []
    for p in images:
        media, data = _image_payload(p)
        content.append({"type": "image", "source": {"type": "base64", "media_type": media, "data": data}})
    content.append({"type": "text", "text": user})
    # Current Claude models reject non-default sampling parameters, so `temperature` is not
    # sent; determinism comes from the strict prompt + the response cache.
    client = anthropic.Anthropic(api_key=s.anthropic_api_key or None)
    resp = client.messages.create(model=s.anthropic_model, max_tokens=MAX_TOKENS, system=system,
                                  messages=[{"role": "user", "content": content}])
    if resp.stop_reason == "refusal":
        raise LLMError("model declined the request (stop_reason=refusal)")
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
    usage = {"in": resp.usage.input_tokens, "out": resp.usage.output_tokens}
    return text, usage


def _call_gemini(s, system: str, user: str, images: list[str], temperature: float) -> tuple[str, dict]:
    from google import genai
    from google.genai import types

    if not s.gemini_model:
        raise LLMUnavailable("GEMINI_MODEL is not set")
    parts: list[Any] = []
    for p in images:
        media, data = _image_payload(p)
        parts.append(types.Part.from_bytes(data=base64.b64decode(data), mime_type=media))
    parts.append(user)
    client = genai.Client(api_key=s.gemini_api_key)
    resp = client.models.generate_content(
        model=s.gemini_model, contents=parts,
        config=types.GenerateContentConfig(system_instruction=system, temperature=temperature,
                                           response_mime_type="application/json"))
    meta = getattr(resp, "usage_metadata", None)
    usage = {"in": getattr(meta, "prompt_token_count", None), "out": getattr(meta, "candidates_token_count", None)}
    return resp.text or "", usage


def _transient(exc: BaseException) -> bool:
    """True for errors worth retrying: busy / rate-limited provider, server error, network trouble."""
    code = getattr(exc, "status_code", None) or getattr(exc, "code", None)
    if isinstance(code, int):
        return code in _TRANSIENT_CODES
    return isinstance(exc, (TimeoutError, ConnectionError)) or bool(_TRANSIENT_TEXT.search(f"{type(exc).__name__}: {exc}"))


def _call_provider(system: str, user: str, images: list[str], temperature: float) -> str:
    """One raw provider call → reply text (busy provider retried, see RETRY_WAITS). Tests monkeypatch this."""
    s = get_settings()
    if s.mock_ai:
        raise LLMUnavailable("MOCK_AI=1: real LLM calls are disabled")
    if not s.has_llm_key:
        raise LLMUnavailable(f"no API key for LLM_PROVIDER={s.llm_provider}")
    call = _call_gemini if s.llm_provider == "gemini" else _call_anthropic
    t0 = time.perf_counter()
    for attempt in range(len(RETRY_WAITS) + 1):
        try:
            text, usage = call(s, system, user, images, temperature)
            break
        except LLMError:
            raise
        except Exception as exc:
            if attempt < len(RETRY_WAITS) and _transient(exc):
                log.warning("LLM %s busy (%s); retry %d/%d in %.0fs", s.llm_provider, str(exc)[:120],
                            attempt + 1, len(RETRY_WAITS), RETRY_WAITS[attempt])
                _sleep(RETRY_WAITS[attempt])
                continue
            raise LLMUnavailable(f"{s.llm_provider} call failed: {exc}") from exc
    log.info("LLM %s: %.1fs, tokens in=%s out=%s", s.llm_provider, time.perf_counter() - t0,
             usage.get("in"), usage.get("out"))
    return text


# ---------- cache ----------
def _cache_key(system: str, user: str, images: list[str], schema) -> str:
    s = get_settings()
    model = s.gemini_model if s.llm_provider == "gemini" else s.anthropic_model
    h = hashlib.sha256()
    for part in (s.llm_provider, model, system, user, _schema_text(schema)):
        h.update(part.encode("utf-8"))
        h.update(b"\0")
    for p in images:
        h.update(Path(p).read_bytes())
    return h.hexdigest()


def _cache_on() -> bool:
    return os.environ.get("LLM_NO_CACHE", "").strip() not in ("1", "true", "yes")


def _cache_path(key: str) -> Path:
    return get_settings().llm_cache_dir / f"{key}.json"


def _cache_get(key: str, adapter: TypeAdapter):
    path = _cache_path(key)
    if not (_cache_on() and path.exists()):
        return None
    try:
        return adapter.validate_python(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        log.warning("ignoring bad LLM cache file %s", path.name)
        return None


def _cache_put(key: str, adapter: TypeAdapter, value) -> None:
    if not _cache_on():
        return
    path = _cache_path(key)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(adapter.dump_python(value, mode="json"), ensure_ascii=False), encoding="utf-8")
    except OSError as exc:  # cache is an optimisation only
        log.warning("could not write LLM cache: %s", exc)


# ---------- public ----------
def _run(system: str, user: str, images: list[str], schema, temperature: float, max_retries: int):
    if not isinstance(system, str) or not isinstance(user, str):
        raise TypeError("system and user must be strings")
    if max_retries < 0:
        raise ValueError("max_retries must be >= 0")
    adapter = _adapter(schema)
    full_system = (f"{system.strip()}\n\nReply with JSON only, no prose. It must validate against "
                   f"this JSON schema:\n{_schema_text(schema)}")
    key = _cache_key(full_system, user, images, schema)
    cached = _cache_get(key, adapter)
    if cached is not None:
        log.info("LLM cache hit %s", key[:10])
        return cached
    prompt, last_err = user, None
    for attempt in range(max_retries + 1):
        reply = _call_provider(full_system, prompt, images, temperature)
        try:
            value = adapter.validate_python(extract_json(reply))
        except (ValueError, ValidationError) as exc:
            last_err = exc
            log.warning("LLM reply invalid (attempt %d/%d): %s", attempt + 1, max_retries + 1, str(exc)[:200])
            prompt = (f"{user}\n\nYour previous reply was not valid:\n{str(exc)[:1500]}\n"
                      f"Previous reply:\n{reply[:3000]}\nReturn ONLY corrected JSON.")
            continue
        _cache_put(key, adapter, value)
        return value
    raise LLMError(f"LLM gave invalid JSON {max_retries + 1} times: {last_err}")


def call_json(system: str, user: str, schema, *, temperature: float = 0.0, max_retries: int = 2) -> Any:
    """Call the LLM, force JSON, validate with Pydantic (TypeAdapter, so lists work).
    On a validation error: re-ask with the error message. Logs tokens + latency."""
    return _run(system, user, [], schema, temperature, max_retries)


def call_vision_json(system: str, user: str, image_paths: list[str], schema) -> Any:
    """Same as call_json, with page images attached (shrunk to ≤ 1568 px)."""
    paths = [str(p) for p in image_paths]
    missing = [p for p in paths if not Path(p).exists()]
    if missing:
        raise FileNotFoundError(f"image not found: {missing[0]}")
    return _run(system, user, paths, schema, 0.0, 2)

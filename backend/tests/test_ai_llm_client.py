"""llm_client: JSON parsing, retry on invalid JSON, disk cache, mock/no-key guards (offline:
the provider is a fake, monkeypatched in)."""
from __future__ import annotations

import pytest
from pydantic import BaseModel

from app.ai import llm_client
from app.ai.llm_client import (LLMError, LLMUnavailable, call_json, call_vision_json, extract_json,
                               load_prompt)


class Item(BaseModel):
    name: str
    qty: int


@pytest.fixture()
def fake(monkeypatch, tmp_path):
    """Real (non-mock) mode with a fake provider that replays scripted replies."""
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.delenv("LLM_NO_CACHE", raising=False)
    calls = []

    def install(*replies):
        queue = list(replies)

        def _fake(system, user, images, temperature):
            calls.append({"system": system, "user": user, "images": images})
            return queue.pop(0)
        monkeypatch.setattr(llm_client, "_call_provider", _fake)
        return calls
    return install


# ---------- busy / rate-limited provider (BUG-20, found with Gemini in P8) ----------
class ProviderError(Exception):
    """Shaped like google.genai / anthropic API errors: an HTTP code on `.code` or `.status_code`."""
    def __init__(self, code, text, attr="code"):
        super().__init__(f"{code} {text}")
        setattr(self, attr, code)


@pytest.fixture()
def flaky(monkeypatch, tmp_path):
    """Real (non-mock) mode; the provider SDK call raises the given errors first, then answers."""
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "test-model")
    sleeps = []
    monkeypatch.setattr(llm_client, "_sleep", sleeps.append)

    def install(*outcomes):
        queue, calls = list(outcomes), []

        def _fake(s, system, user, images, temperature):
            calls.append(user)
            out = queue.pop(0)
            if isinstance(out, BaseException):
                raise out
            return out, {}
        monkeypatch.setattr(llm_client, "_call_gemini", _fake)
        return calls, sleeps
    return install


def test_busy_provider_is_retried_with_growing_waits(flaky):
    calls, sleeps = flaky(ProviderError(503, "UNAVAILABLE. high demand"),
                          ProviderError(429, "RESOURCE_EXHAUSTED", attr="status_code"),
                          '{"name": "oats", "qty": 2}')
    assert call_json("sys", "user", Item) == Item(name="oats", qty=2)
    assert len(calls) == 3 and len(sleeps) == 2 and 0 < sleeps[0] < sleeps[1]


def test_network_errors_are_retried(flaky):
    calls, sleeps = flaky(ConnectionError("Connection reset by peer"), TimeoutError("read timed out"),
                          '{"name": "oats", "qty": 2}')
    assert call_json("sys", "user", Item).qty == 2 and len(calls) == 3


def test_busy_provider_gives_up_after_three_retries(flaky):
    calls, sleeps = flaky(*[ProviderError(503, "UNAVAILABLE")] * 5)
    with pytest.raises(LLMUnavailable, match="503"):
        call_json("sys", "user", Item)
    assert len(calls) == 4 and len(sleeps) == 3
    assert sum(sleeps) <= 20          # one call never waits more than 20 s in total


def test_permanent_provider_errors_are_not_retried(flaky):
    for err in (ProviderError(404, "NOT_FOUND: model is no longer available"), ProviderError(400, "INVALID_ARGUMENT"),
                ProviderError(401, "API key not valid", attr="status_code")):
        calls, sleeps = flaky(err)
        with pytest.raises(LLMUnavailable):
            call_json("sys", f"user {err}", Item)
        assert len(calls) == 1 and sleeps == []


# ---------- extract_json ----------
def test_extract_json_plain_fenced_and_wrapped():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('```json\n[1, 2]\n```') == [1, 2]
    assert extract_json('Here you go: {"a": [1]} thanks') == {"a": [1]}


def test_extract_json_bad_input():
    with pytest.raises(ValueError):
        extract_json("")
    with pytest.raises(ValueError):
        extract_json("no json here")


# ---------- call_json ----------
def test_call_json_valid_first_time(fake):
    calls = fake('{"name": "oats", "qty": 2}')
    out = call_json("sys", "user", Item)
    assert out == Item(name="oats", qty=2) and len(calls) == 1
    assert "JSON schema" in calls[0]["system"]


def test_retry_after_invalid_json(fake):
    calls = fake("not json at all", '{"name": "oats"}', '{"name": "oats", "qty": 3}')
    out = call_json("sys", "user", Item, max_retries=2)
    assert out.qty == 3 and len(calls) == 3
    assert "not valid" in calls[1]["user"] and "qty" in calls[2]["user"]     # error message re-sent


def test_retries_exhausted_raises(fake):
    fake("bad", "still bad")
    with pytest.raises(LLMError):
        call_json("sys", "user", Item, max_retries=1)


def test_list_schema_uses_typeadapter(fake):
    fake('[{"name": "a", "qty": 1}, {"name": "b", "qty": 2}]')
    out = call_json("sys", "user", list[Item])
    assert [i.name for i in out] == ["a", "b"]


def test_cache_hit_skips_provider(fake):
    calls = fake('{"name": "oats", "qty": 2}')
    first = call_json("sys", "same prompt", Item)
    second = call_json("sys", "same prompt", Item)       # queue is empty: a 2nd call would crash
    assert first == second and len(calls) == 1


def test_cache_can_be_disabled(fake, monkeypatch):
    monkeypatch.setenv("LLM_NO_CACHE", "1")
    calls = fake('{"name": "a", "qty": 1}', '{"name": "a", "qty": 1}')
    call_json("sys", "p", Item)
    call_json("sys", "p", Item)
    assert len(calls) == 2


def test_different_prompt_is_a_cache_miss(fake):
    calls = fake('{"name": "a", "qty": 1}', '{"name": "b", "qty": 2}')
    assert call_json("sys", "p1", Item).name == "a"
    assert call_json("sys", "p2", Item).name == "b"
    assert len(calls) == 2


def test_bad_arguments(fake):
    fake()
    with pytest.raises(TypeError):
        call_json(None, "u", Item)
    with pytest.raises(ValueError):
        call_json("s", "u", Item, max_retries=-1)


# ---------- guards ----------
def test_mock_mode_never_calls_a_provider(monkeypatch, tmp_path):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    with pytest.raises(LLMUnavailable):
        call_json("sys", "user", Item)


def test_missing_key_is_unavailable(monkeypatch, tmp_path):
    monkeypatch.setenv("MOCK_AI", "0")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    with pytest.raises(LLMUnavailable):
        call_json("sys", "user", Item)


# ---------- vision ----------
def test_vision_passes_images(fake, tmp_path):
    from PIL import Image
    img = tmp_path / "0.png"
    Image.new("RGB", (40, 30), "white").save(img)
    calls = fake('[{"name": "dipper", "qty": 1}]')
    out = call_vision_json("sys", "find honey", [str(img)], list[Item])
    assert out[0].name == "dipper" and calls[0]["images"] == [str(img)]


def test_vision_missing_image(fake):
    fake()
    with pytest.raises(FileNotFoundError):
        call_vision_json("sys", "u", ["nope/0.png"], list[Item])


# ---------- prompts ----------
@pytest.mark.parametrize("name", ["email_extractor", "element_labeler", "locator", "impact", "vision", "conflicts"])
def test_prompts_follow_the_llm_design_rules(name):
    text = load_prompt(name)
    assert "# Role" in text and "# Example" in text and "Output" in text
    assert "If unknown, return" in text and "Never invent" in text


def test_load_prompt_missing():
    with pytest.raises(FileNotFoundError):
        load_prompt("does_not_exist")

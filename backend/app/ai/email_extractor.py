"""Email → atomic ChangeRequests (F1).

The email is split into numbered sentences, the LLM extracts atomic changes, then code
checks every change: `email_quote` must be a verbatim substring of the email (else it is
repaired to the numbered sentence, or the change is dropped), and numbers in old/new
values must appear in the email (else they become null). An ingredient value loses
"only" / "just" (BUG-23), and a pack has one net weight / servings / barcode: if the email
gives two, only the first is kept and the conflict check asks (BUG-24, prompt rule). Text
"removed" because it is being replaced is a replace (new copy may be unknown → null; BUG-25).
MOCK_AI=1 → `mocks.mock_changes`.

Example:
    >>> [c.element_type for c in extract_changes(open("samples/email.txt").read())]
    ['net_weight', 'ingredients', 'ingredients', 'tagline', 'barcode']
"""
from __future__ import annotations

import logging
import re

from rapidfuzz import fuzz

from ..config import get_settings
from ..parsing.search import normalize
from ..schemas import ChangeRequest
from . import mocks
from .llm_client import call_json, load_prompt
from .llm_models import RawChange
from .textutil import split_sentences, unknown_numbers

log = logging.getLogger(__name__)
SINGLE_VALUE = {"net_weight", "servings", "barcode"}       # one per pack: a 2nd value is a conflict, not a change
_ONLY = re.compile(r"^\s*(?:only|just)\s+|\s+only\s*[.!]?\s*$", re.I)
_REPLACED = re.compile(r"\breplac(?:e|es|ed|ing)\b|\bnew (?:line|copy|text|tagline|wording)\b", re.I)


def _verbatim(quote: str, email: str, sentences: list[str], line: int) -> str | None:
    """The quote if it is in the email; else the best-matching sentence; else None."""
    q = (quote or "").strip().strip('"')
    if q and q in email:
        return q
    if q and normalize(q) in normalize(email):           # only quote style / spacing differs
        for s in sentences:
            if normalize(q) in normalize(s):
                return s
    cands = sentences[line - 1:line] if 1 <= line <= len(sentences) else []
    cands += sentences
    best = max(cands, key=lambda s: fuzz.partial_ratio(normalize(q), normalize(s)), default=None)
    if best and q and fuzz.partial_ratio(normalize(q), normalize(best)) >= 85:
        return best
    return None


def _line_of(quote: str, sentences: list[str], fallback: int) -> int:
    for i, s in enumerate(sentences, 1):
        if quote in s or s in quote:
            return i
    return fallback


def clean_changes(raws: list[RawChange], email_text: str) -> list[ChangeRequest]:
    """Code checks on LLM output (verbatim quotes, no invented numbers, no duplicates)."""
    sentences = split_sentences(email_text)
    out: list[ChangeRequest] = []
    seen = set()
    for rc in raws:
        quote = _verbatim(rc.email_quote, email_text, sentences, rc.email_line)
        if quote is None:
            log.warning("dropping change with non-verbatim quote: %r", rc.email_quote[:80])
            continue
        data = rc.model_dump()
        data["email_quote"] = quote
        data["email_line"] = _line_of(quote, sentences, rc.email_line)
        for field in ("old_value", "new_value"):
            if data[field] is not None and not str(data[field]).strip():
                data[field] = None
            if data[field] and unknown_numbers(data[field], [email_text]):
                log.warning("%s %r has numbers not in the email → null", field, data[field])
                data[field] = None
        sentence = sentences[data["email_line"] - 1] if 1 <= data["email_line"] <= len(sentences) else quote
        if data["action"] == "remove" and _REPLACED.search(f"{quote} {sentence}"):
            data["action"] = "replace"
        if data["element_type"] == "ingredients" and data["new_value"]:
            data["new_value"] = _ONLY.sub("", data["new_value"]).strip() or data["new_value"]
        if not (data["target_hint"] or "").strip():
            data["target_hint"] = data["old_value"] or data["element_type"].replace("_", " ")
        key = (data["element_type"], data["action"], normalize(data["target_hint"]), normalize(data["new_value"] or ""))
        if key in seen:
            continue
        if data["element_type"] in SINGLE_VALUE and any(c.element_type == data["element_type"] for c in out):
            log.warning("2nd %s change %r dropped: the email contradicts itself (conflict question asks)",
                        data["element_type"], data["new_value"])
            continue
        seen.add(key)
        out.append(ChangeRequest(id=f"C{len(out) + 1}", **data))
    return out


def _numbered(email_text: str) -> str:
    return "\n".join(f"{i}. {s}" for i, s in enumerate(split_sentences(email_text), 1))


def extract_changes(email_text: str) -> list[ChangeRequest]:
    """Atomic changes the email asks for, ids C1…; [] for an email with no packaging change."""
    if not isinstance(email_text, str):
        raise TypeError("email_text must be a string")
    if not email_text.strip():
        return []
    if get_settings().mock_ai:
        return clean_changes([RawChange(**c.model_dump(exclude={"id"})) for c in mocks.mock_changes(email_text)],
                             email_text)
    user = (f"EMAIL (verbatim):\n<<<\n{email_text}\n>>>\n\nNUMBERED SENTENCES:\n{_numbered(email_text)}\n\n"
            "Return the JSON list of atomic changes.")
    raws = call_json(load_prompt("email_extractor"), user, list[RawChange])
    return clean_changes(raws, email_text)

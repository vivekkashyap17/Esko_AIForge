"""P1 gate: sample files and answer key are present and well-formed."""
from __future__ import annotations

import re

import pytest

from run_eval import has_any


def _element_types() -> set[str]:
    from typing import get_args
    from app.schemas import ElementType
    return set(get_args(ElementType))


def test_email_is_byte_exact_copy_of_claude_md(sample_email, repo_root):
    md = (repo_root / "RevBrief_AI_project_files" / "CLAUDE.md").read_text(encoding="utf-8")
    block = re.search(r"stored in `samples/email.txt`\):\s*```\s*\n(.*?)\n```", md, re.S)
    assert block, "email block not found in CLAUDE.md"
    assert sample_email == block.group(1)
    from app.dev_mocks import MOCK_EMAIL
    assert sample_email == MOCK_EMAIL
    assert (repo_root / "samples" / "email.txt").read_bytes() == MOCK_EMAIL.encode("utf-8")


def test_four_email_variants(email_variants):
    assert set(email_variants) == {"missing_info", "conflict", "extra_change", "irrelevant"}
    assert all(len(t.strip()) >= 20 for t in email_variants.values())


def test_variant_contents(email_variants):
    v = email_variants
    assert "Berry good mornings" not in v["missing_info"] and "Start tapping" in v["missing_info"]
    assert "500 g" in v["conflict"] and "600 g" in v["conflict"]
    assert "allergen" in v["extra_change"].lower()
    assert not re.search(r"\b(480|600|honey|barcode|tagline)\b", v["irrelevant"], re.I)


def test_answer_key_well_formed(answer_key):
    types = _element_types()
    ids = [k["id"] for k in answer_key["rows"]]
    assert len(ids) == len(set(ids))
    change_ids = {c["id"] for c in answer_key["changes"]}
    assert len(change_ids) == 5
    for k in answer_key["rows"]:
        assert set(k["element_types"]) <= types, k["id"]
        assert k["current_any"] and k["change"] in change_ids
        assert k["source"] in {"email", "inferred", "spec", "user_answer"}
        if k["must_ask"]:
            assert k["expected_new_value"] is None, f"{k['id']}: must_ask rows never have a value"
    for c in answer_key["changes"]:
        assert c["element_type"] in types
    for section in ("questions", "warnings", "do_not_change"):
        assert all(i["keywords_any"] for i in answer_key[section])


def test_answer_key_covers_features_section_3(answer_key):
    """Every FEATURES.md §3 item 1-20 is a row, question, warning or do-not-change item."""
    refs = " ".join(str(i.get("feature_ref", "")) for s in ("rows", "questions", "warnings", "do_not_change")
                    for i in answer_key[s])
    covered = {int(n) for n in re.findall(r"3\.(\d+)", refs)}
    covered.add(16)   # text fit = evidence_any on K12
    assert covered >= set(range(1, 21)), sorted(set(range(1, 21)) - covered)


def test_key_quotes_match_email(answer_key, sample_email):
    """The old tagline is quoted in the email; the key must use the same text."""
    tagline = next(k for k in answer_key["rows"] if k["id"] == "K12")
    assert tagline["current_text"] in sample_email
    assert tagline["expected_new_value"] in sample_email


def test_answer_key_verified_against_pdf(answer_key, sample_pdf):
    """Gate item: every key row was checked by hand and its current_text is on the PDF."""
    import pymupdf as fitz
    with fitz.open(sample_pdf) as doc:
        pdf_text = " ".join(p.get_text() for p in doc)
    unverified = [k["id"] for k in answer_key["rows"] + answer_key["do_not_change"]
                  if not k.get("verified_on_pdf")]
    assert not unverified, f"answer_key items not checked against the PDF yet: {unverified}"
    for k in answer_key["rows"] + answer_key["do_not_change"]:
        assert k.get("on_artwork") in (True, False), f"{k['id']}: on_artwork must be decided"
        if k.get("on_artwork") and k.get("current_text") and k.get("text_on_pdf", True):
            assert has_any(pdf_text, [k["current_text"]]), f"{k['id']} text not on PDF"
        if k.get("on_artwork") is False:
            assert not k.get("required"), f"{k['id']}: not on artwork but required"


@pytest.mark.parametrize("name", ["artwork_480g.pdf", "spec_sheet.xlsx"])
def test_sample_binaries_present(repo_root, name):
    path = repo_root / "samples" / name
    if not path.exists():
        pytest.skip(f"samples/{name} missing - download from HackerEarth")
    head = path.read_bytes()[:4]
    assert head.startswith(b"%PDF") if name.endswith(".pdf") else head.startswith(b"PK")

"""Orchestrator: inputs → Brief (ARCHITECTURE.md §1). Every step updates the job status
and is wrapped: a failing step adds "<step> failed: <msg>" to brief.warnings and the
pipeline continues with what it has (§8).

Example:
    >>> job = store.create_job(email, pdf_bytes, "artwork.pdf")
    >>> prepare_artwork(job.job_id)          # parse + render (done at upload)
    >>> brief = run_analysis(job.job_id)
    >>> store.get(job.job_id).status.step
    'done'
"""
from __future__ import annotations

import logging
from typing import Callable, TypeVar

from .ai.conflicts import find_conflicts_and_gaps, print_readiness_warnings
from .ai.do_not_change import build_do_not_change
from .ai.element_labeler import label_elements
from .ai.email_extractor import extract_changes
from .ai.email_rows import build_email_rows
from .ai.guard import verify_rows
from .ai.impact import infer_impacts
from .ai.llm_client import LLMError
from .ai.vision import detect_imagery, image_rows, imagery_keywords
from .parsing.pdf_extract import extract_artwork
from .parsing.search import normalize
from .rules.ripple import apply_ripple_rules
from .schemas import ArtworkModel, Brief, BriefRow, Evidence
from .spec.reader import read_spec, spec_vs_artwork, spec_vs_changes
from .store import Job, store

log = logging.getLogger(__name__)
T = TypeVar("T")


# ---------- merge ----------
def _priority(row: BriefRow) -> int:
    """email > spec > user_answer > rule (deterministic) > AI-inferred."""
    if row.source_type == "email":
        return 0
    if row.source_type == "spec":
        return 1
    if row.source_type == "user_answer":
        return 2
    if row.source_ref.startswith("Rule from") or any(e.kind == "rule" for e in row.evidence):
        return 3
    return 4


def _overlap(a, b) -> bool:
    return a.page == b.page and a.x0 < b.x1 and b.x0 < a.x1 and a.y0 < b.y1 and b.y0 < a.y1


def _same_target(a: BriefRow, b: BriefRow) -> bool:
    if a.element_type != b.element_type:
        # Same change in the same place is one row even when the labels differ (BUG-21: the LLM called the
        # tagline 'marketing_copy' in the email and 'tagline' on the artwork → duplicate row).
        return bool(a.related_change_id and a.related_change_id == b.related_change_id and a.bboxes and b.bboxes
                    and any(_overlap(x, y) for x in a.bboxes for y in b.bboxes))
    if a.source_type == b.source_type == "email" and a.related_change_id != b.related_change_id:
        return False                     # two requested edits inside one element (oil + honey)
    if a.bboxes and b.bboxes:
        return any(_overlap(x, y) for x in a.bboxes for y in b.bboxes)
    return bool(a.current_value and b.current_value) and normalize(a.current_value) == normalize(b.current_value)


def _absorb(keep: BriefRow, other: BriefRow) -> BriefRow:
    seen = {(e.kind, e.text, e.ref) for e in keep.evidence}
    extra = [e for e in other.evidence if (e.kind, e.text, e.ref) not in seen]
    upd = {"evidence": keep.evidence + extra,
           "question_ids": keep.question_ids + [q for q in other.question_ids if q not in keep.question_ids]}
    if keep.new_value is None and other.new_value is not None and _priority(other) <= 3:
        upd.update(new_value=other.new_value, needs_input=False)      # deterministic rule filled it
    if not keep.bboxes and other.bboxes:
        upd.update(bboxes=other.bboxes, location_text=other.location_text)
    return keep.model_copy(update=upd)


def merge_rows(*row_lists: list[BriefRow]) -> list[BriefRow]:
    """De-duplicate by (element_type, overlapping bbox). Prefer email > spec > rule >
    inferred; evidence of the dropped row is kept. Re-number R1..Rn (first-seen order)."""
    merged: list[BriefRow] = []
    for rows in row_lists:
        for row in rows or []:
            idx = next((i for i, m in enumerate(merged) if _same_target(m, row)), None)
            if idx is None:
                merged.append(row.model_copy(deep=True))
                continue
            cur = merged[idx]
            if _priority(row) < _priority(cur):
                merged[idx] = _absorb(row.model_copy(deep=True), cur)
            else:
                merged[idx] = _absorb(cur, row)
    return [r.model_copy(update={"id": f"R{i}"}) for i, r in enumerate(merged, 1)]


# ---------- steps ----------
def prepare_artwork(job_id: str) -> ArtworkModel:
    """Parse + render the uploaded PDF (raises ValueError for a bad PDF)."""
    job = store.get(job_id)
    art = extract_artwork(str(job.artwork_path), job_id, str(job.job_dir))
    store.set_artwork(job_id, art)
    return art


def _product_name(art: ArtworkModel, spec) -> str:
    if spec and spec.fields.get("product_name"):
        return spec.fields["product_name"]
    names = [e.text for e in art.elements if e.element_type in ("brand_logo", "product_name") and e.text]
    return " ".join(dict.fromkeys(names))[:120]


class _Run:
    def __init__(self, job: Job):
        self.job, self.warnings = job, []

    def step(self, name: str, progress: int, message: str, fn: Callable[[], T], default: T) -> T:
        store.set_status(self.job.job_id, name, progress, message)
        try:
            return fn()
        except LLMError as exc:   # expected without a key / when the provider is down
            log.warning("pipeline step %s failed: %s", name, exc)
            self.warnings.append(f"{name} failed: {type(exc).__name__}: {exc}")
            return default
        except Exception as exc:  # §8: never crash the pipeline
            log.exception("pipeline step %s failed", name)
            self.warnings.append(f"{name} failed: {type(exc).__name__}: {exc}")
            return default


def run_analysis(job_id: str) -> Brief:
    job = store.get(job_id)
    if job is None:
        raise KeyError(job_id)
    run = _Run(job)
    empty = ArtworkModel(job_id=job_id, source_file=job.artwork_name, pages=[], blocks=[])

    art = run.step("parsing", 5, "Reading artwork (text, positions, panels)",
                   lambda: job.artwork or prepare_artwork(job_id), empty)
    labelled = run.step("parsing", 12, "Labelling artwork elements", lambda: label_elements(art), art.elements)
    art = art.model_copy(update={"elements": labelled})
    store.set_artwork(job_id, art)
    spec = run.step("parsing", 15, "Reading spec sheet",
                    lambda: read_spec(str(job.spec_path)) if job.spec_path else None, None)

    changes = run.step("reading_email", 25, "Understanding the email", lambda: extract_changes(job.email_text), [])
    store.set_status(job_id, "reading_email", 30, f"Found {len(changes)} requested changes")
    email_rows = run.step("locating", 40, f"Locating {len(changes)} changes on artwork",
                          lambda: build_email_rows(changes, art), [])
    rules = run.step("ripple", 50, "Applying deterministic rules (weights, servings, nutrition)",
                     lambda: apply_ripple_rules(changes, art, spec), [])
    rows = merge_rows(email_rows, rules)
    impacts = run.step("inferring", 62, "Finding hidden impacts", lambda: infer_impacts(changes, art, rows), [])
    pngs = [str(job.pages_dir / f"{p.page}.png") for p in art.pages]
    images = run.step("inferring", 70, "Checking images",
                      lambda: image_rows(detect_imagery(pngs, imagery_keywords(changes)), changes, art), [])
    rows = merge_rows(rows, impacts, images)
    rows = run.step("checking", 80, "Checking every value against the artwork", lambda: verify_rows(rows, art), rows)
    questions = run.step("questions", 88, "Checking for conflicts & missing info",
                         lambda: find_conflicts_and_gaps(changes, rows, art, spec, job.email_text), [])
    dnc = run.step("questions", 94, "Building do-not-change list", lambda: build_do_not_change(art, rows), [])
    spec_warn = run.step("questions", 96, "Cross-checking spec sheet",
                         lambda: (spec_vs_changes(spec, changes) + spec_vs_artwork(spec, art)) if spec else [], [])

    job.base_warnings = run.warnings + spec_warn
    brief = Brief(job_id=job_id, product_name=_product_name(art, spec), changes=changes, rows=rows,
                  questions=questions, do_not_change=dnc,
                  warnings=print_readiness_warnings(rows, questions) + job.base_warnings)
    store.set_brief(job_id, brief)
    for r in rows:
        store.add_audit(job_id, "rule" if _priority(r) == 3 else "ai", "row_created", row_id=r.id,
                        detail=r.source_ref)
    store.set_status(job_id, "done", 100, f"Found {len(rows)} rows and {len(questions)} questions"
                     + (f" ({len(run.warnings)} step(s) failed)" if run.warnings else ""))
    return brief


def refresh_warnings(job: Job, brief: Brief) -> Brief:
    """Recompute print-readiness warnings after answers / edits."""
    brief.warnings = print_readiness_warnings(brief.rows, brief.questions) + job.base_warnings
    return brief


def user_edit_evidence(value: str) -> Evidence:
    return Evidence(kind="user_answer", text=value, ref="user edit")

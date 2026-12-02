# ARCHITECTURE.md — RevBrief AI

This file is the **contract** between team members. If you code exactly against the schemas, function signatures and API in this file, everyone's parts will plug together without merge conflicts.

---

## 1. High-level flow

```
            ┌──────────────┐   ┌───────────────┐   ┌──────────────┐
 Inputs ──► │ artwork.pdf  │   │  email.txt    │   │ spec.xlsx    │ (optional)
            └──────┬───────┘   └──────┬────────┘   └──────┬───────┘
                   │                  │                   │
         [Rahul] parsing/        [Suchismita] ai/    [Narayan] spec/
         extract text blocks     email_extractor     read_spec
         + bbox + font + page    → ChangeRequest[]   → SpecSheet
         images                                       
                   │                  │                   │
                   ▼                  ▼                   │
         [Suchismita] ai/element_labeler                  │
         blocks → semantic ArtworkElement[]               │
         (net_weight, ingredients, nutrition_facts,       │
          tagline, barcode, claim, image…)                │
                   │                                      │
                   ▼                                      ▼
   ┌────────────────────────────────────────────────────────────────┐
   │ [Rahul] pipeline.run_analysis()  — orchestrator                │
   │   1. locate each ChangeRequest   (ai/locator + parsing/search) │
   │   2. explicit rows               (email → BriefRow)            │
   │   3. deterministic ripple rules  (rules/ripple.py)             │
   │   4. AI impact inference         (ai/impact.py)                │
   │   5. vision imagery check        (ai/vision.py)                │
   │   6. merge + de-duplicate rows   (pipeline)                    │
   │   7. anti-hallucination guard    (ai/guard.py)                 │
   │   8. conflicts + questions       (ai/conflicts.py)             │
   │   9. do-not-change list          (ai/do_not_change.py)         │
   └───────────────────────────┬────────────────────────────────────┘
                               ▼
                         Brief (JSON)  ──► [Vivek] React UI
                               │              review / answer / accept / edit / reject
                               │◄─────────────  POST answers → ai/answers.apply_answers
                               ▼
                 [Narayan] export/  → brief.pdf, brief.xlsx, annotated_artwork.pdf, agency email
                               ▼
                 (stretch) [Rahul+Suchismita] verify/ → revised artwork check
```

---

## 2. Folder structure

```
revbrief-ai/
├── CLAUDE.md  ARCHITECTURE.md  FEATURES.md  DESIGN.md  DOC.md  TEST.md
├── progress/                         one handoff file per phase: P0_rahul.md, P1_ayush.md … (each by its phase owner)
├── qa/                               (Vivek)  QA_REPORT.md, BUGS.md, img/
├── README.md                         (Ayush)
├── .gitignore  .env.example  run.sh  run.bat   (Rahul)
├── backend/
│   ├── requirements.txt  pytest.ini  (Rahul)
│   ├── data/                         (git-ignored; runtime job files)
│   ├── app/
│   │   ├── main.py                   (Rahul)  FastAPI app + all routes
│   │   ├── config.py                 (Rahul)  env settings
│   │   ├── schemas.py                (Rahul)  ALL Pydantic models (section 4)
│   │   ├── store.py                  (Rahul)  in-memory job store + audit trail
│   │   ├── dev_mocks.py              (Rahul)  mock_artwork(), mock_brief() for P0 routes, Narayan & Vivek
│   │   ├── pipeline.py               (Rahul)  orchestrator
│   │   ├── parsing/                  (Rahul)
│   │   │   ├── pdf_extract.py        extract_artwork()
│   │   │   ├── sample_artwork.json   real parse of the sample (made in P2)
│   │   │   ├── render.py             render_pages()
│   │   │   ├── panels.py             detect_panels()
│   │   │   └── search.py             find_occurrences(), fuzzy helpers
│   │   ├── rules/                    (Rahul)
│   │   │   ├── units.py              grams → US net weight strings
│   │   │   ├── servings.py           servings per container
│   │   │   ├── text_fit.py           will new text fit in old box?
│   │   │   └── ripple.py             apply_ripple_rules()
│   │   ├── verify/                   (Rahul, stretch)
│   │   │   └── diff.py               verify_revision()
│   │   ├── ai/                       (Suchismita)
│   │   │   ├── llm_client.py         call_json(), call_vision_json()
│   │   │   ├── prompts/*.md
│   │   │   ├── mocks.py              fixtures when MOCK_AI=1
│   │   │   ├── element_labeler.py    label_elements()
│   │   │   ├── email_extractor.py    extract_changes()
│   │   │   ├── locator.py            locate()
│   │   │   ├── impact.py             infer_impacts()
│   │   │   ├── vision.py             detect_imagery()
│   │   │   ├── guard.py              verify_rows()
│   │   │   ├── conflicts.py          find_conflicts_and_gaps()
│   │   │   ├── answers.py            apply_answers()
│   │   │   ├── do_not_change.py      build_do_not_change()
│   │   │   └── verify_semantic.py    (stretch) semantic check of revised artwork
│   │   ├── spec/                     (Narayan)
│   │   │   └── reader.py             read_spec()
│   │   └── export/                   (Narayan)
│   │       ├── brief_pdf.py          render_brief_pdf()
│   │       ├── brief_xlsx.py         render_brief_xlsx()
│   │       ├── annotate.py           annotate_artwork()
│   │       ├── agency_email.py       render_agency_email()
│   │       └── _try_exports.py       builds all outputs from mocks
│   └── tests/                        conftest.py + test_eval_* (Ayush) · test_api_*, test_parsing_*,
│                                     test_rules_*, test_integration_*, test_verify_* (Rahul) ·
│                                     test_ai_* (Suchismita) · test_spec_*, test_export_* (Narayan)
├── frontend/                         (Vivek)
│   ├── package.json  vite.config.js  tailwind.config.js  index.html
│   └── src/
│       ├── main.jsx  App.jsx  api.js
│       ├── mocks/brief.json  mocks/artwork.json
│       ├── pages/   UploadPage.jsx  AnalyzingPage.jsx  ReviewPage.jsx  ExportPage.jsx  VerifyPage.jsx
│       ├── components/  ArtworkViewer.jsx  BriefTable.jsx  RowEditor.jsx  QuestionPanel.jsx
│                        DoNotChangeList.jsx  Badge.jsx  ConfidenceBar.jsx  StepProgress.jsx  EvidencePopover.jsx
│       └── **/*.test.jsx   (vitest)
├── samples/                          (Ayush)
│   ├── artwork_480g.pdf   spec_sheet.xlsx   email.txt
│   ├── email_variants/  missing_info.txt  conflict.txt  extra_change.txt  irrelevant.txt
│   └── artwork_600g_revised.pdf      (for Verify demo; hand-edited copy)
├── eval/                             (Ayush)
│   ├── answer_key.json   run_eval.py (--demo | --brief x.json)   make_revised.py (stretch)
└── submission/                       (Ayush)
    ├── writeup.md  architecture.png  demo_script.md  eval_result.md  pitch_notes.md  demo link
```

---

## 3. Environment (`.env.example`, owned by Rahul)

```
LLM_PROVIDER=anthropic          # anthropic | gemini
ANTHROPIC_API_KEY=
ANTHROPIC_MODEL=claude-sonnet-5-5
GEMINI_API_KEY=
GEMINI_MODEL=                   # put the current Gemini Flash/Pro model name
MOCK_AI=0                       # 1 = no LLM calls, use fixtures
FUZZY_THRESHOLD=88
RENDER_DPI=150
DATA_DIR=backend/data
```

`requirements.txt` (Rahul pre-fills on day 1):
```
fastapi
uvicorn[standard]
python-multipart
pydantic>=2
python-dotenv
pymupdf
rapidfuzz
openpyxl
pandas
reportlab
anthropic
google-genai
pillow
pytest
httpx
```

---

## 4. Data models — `backend/app/schemas.py` (copy EXACTLY)

```python
from __future__ import annotations
from typing import Literal, Optional
from pydantic import BaseModel, Field
from datetime import datetime

# ---------- geometry & raw artwork ----------
class BBox(BaseModel):
    page: int                      # 0-based
    x0: float; y0: float; x1: float; y1: float   # PDF points, origin top-left

class TextBlock(BaseModel):
    id: str                        # "B0_12"
    text: str
    bbox: BBox
    font: str = ""
    size: float = 0.0              # font size in pt
    color: str = "#000000"
    panel: Optional[str] = None    # "front" | "back" | "side_left" | "side_right" | "top" | "bottom" | None

class PageInfo(BaseModel):
    page: int
    width: float                   # points
    height: float
    image_url: str                 # "/api/jobs/{job_id}/pages/{page}.png"
    image_width: int               # pixels
    image_height: int

ElementType = Literal[
    "brand_logo", "product_name", "flavor_name", "net_weight", "ingredients",
    "allergen_statement", "nutrition_facts", "servings", "tagline", "marketing_copy",
    "claim", "barcode", "manufacturer_address", "storage_instructions", "website_social",
    "certification_logo", "image", "other"]

class ArtworkElement(BaseModel):
    id: str                        # "E1"
    element_type: ElementType
    label: str                     # human label, e.g. "Net weight – front panel"
    text: str                      # full text of the element ("" for images)
    block_ids: list[str] = []
    bbox: BBox
    panel: Optional[str] = None

class ArtworkModel(BaseModel):
    job_id: str
    source_file: str
    pages: list[PageInfo]
    blocks: list[TextBlock]
    elements: list[ArtworkElement] = []
    panels: dict[str, BBox] = {}   # panel name → area

# ---------- spec sheet ----------
class SpecSheet(BaseModel):
    fields: dict[str, str]         # normalised key → value, e.g. "net_weight": "480 g"
    raw_rows: list[list[str]] = []
    source_file: str = ""

# ---------- email ----------
ChangeAction = Literal["replace", "remove", "add", "leave_empty", "update"]

class ChangeRequest(BaseModel):
    id: str                        # "C1"
    element_type: ElementType
    action: ChangeAction
    target_hint: str               # what to look for on artwork, e.g. "480 g", "honey"
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    email_quote: str               # exact sentence/fragment from email
    email_line: int = 1            # sentence number in the email (1-based)

# ---------- brief ----------
SourceType = Literal["email", "inferred", "user_answer", "spec"]
RowStatus = Literal["pending", "accepted", "edited", "rejected"]

class Evidence(BaseModel):
    kind: Literal["email", "artwork", "spec", "user_answer", "rule", "vision"]
    text: str                      # the quoted evidence
    ref: Optional[str] = None      # "email line 2", "B0_12", "Q3", "rule:net_weight_us_dual"
    bbox: Optional[BBox] = None

class BriefRow(BaseModel):
    id: str                        # "R1"
    element: str                   # "Net weight statement (front panel)"
    element_type: ElementType
    current_value: Optional[str]   # exact text on artwork; None if new element
    new_value: Optional[str]       # None = unknown → needs_input
    location_text: str             # "Front panel, bottom-left"
    bboxes: list[BBox] = []
    reason: str
    source_type: SourceType
    source_ref: str                # "Email line 1" | "Inferred from C1 (480 g → 600 g)" | "Q2 answer"
    evidence: list[Evidence] = []
    confidence: float = Field(ge=0, le=1, default=0.8)
    verified_on_artwork: bool = True
    needs_input: bool = False
    question_ids: list[str] = []
    status: RowStatus = "pending"
    user_note: Optional[str] = None
    related_change_id: Optional[str] = None   # "C1"

class Question(BaseModel):
    id: str                        # "Q1"
    kind: Literal["missing_info", "conflict", "confirm_inference"]
    text: str
    why: str                       # why we ask (shown to user)
    options: list[str] = []
    allow_free_text: bool = True
    blocking: bool = True          # must be answered before finalize
    related_row_ids: list[str] = []
    answer: Optional[str] = None

class DoNotChange(BaseModel):
    id: str                        # "D1"
    element: str
    current_value: str
    location_text: str
    bbox: Optional[BBox] = None
    reason: str                    # "Not affected by any requested change"

class Brief(BaseModel):
    job_id: str
    product_name: str = ""
    changes: list[ChangeRequest] = []
    rows: list[BriefRow] = []
    questions: list[Question] = []
    do_not_change: list[DoNotChange] = []
    warnings: list[str] = []
    finalized: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)

# ---------- API helpers ----------
class AnswerItem(BaseModel):
    question_id: str
    answer: str

class AnswersIn(BaseModel):
    answers: list[AnswerItem]

class RowPatch(BaseModel):
    status: Optional[RowStatus] = None
    new_value: Optional[str] = None
    user_note: Optional[str] = None

class JobStatus(BaseModel):
    job_id: str
    step: str                      # "parsing" | "reading_email" | "locating" | "ripple" | "inferring" | "checking" | "questions" | "done" | "error"
    progress: int                  # 0–100
    message: str = ""

class VerifyResult(BaseModel):
    row_id: str
    status: Literal["applied", "not_applied", "partially_applied", "cannot_verify"]
    found_text: Optional[str] = None
    bbox: Optional[BBox] = None
    note: str = ""

class VerifyReport(BaseModel):
    job_id: str
    results: list[VerifyResult]
    unexpected_changes: list[str] = []   # do-not-change items that changed
```

---

## 5. REST API (FastAPI, prefix `/api`, owned by Rahul)

| Method | Path | Body | Returns | Notes |
|---|---|---|---|---|
| POST | `/api/jobs` | multipart: `artwork` (pdf), `email_text` (str), `spec` (xlsx, optional) | `{job_id}` | saves files to `data/jobs/<id>/` |
| POST | `/api/demo` | – | `{job_id}` | creates a job from `samples/` (one-click demo) |
| POST | `/api/jobs/{id}/analyze` | – | `Brief` | runs `pipeline.run_analysis` (sync, ≤ 90 s) |
| GET | `/api/jobs/{id}/status` | – | `JobStatus` | frontend polls every 1 s during analyze |
| GET | `/api/jobs/{id}/artwork` | – | `ArtworkModel` | pages + blocks + elements |
| GET | `/api/jobs/{id}/pages/{n}.png` | – | image | rendered page |
| GET | `/api/jobs/{id}/brief` | – | `Brief` | |
| POST | `/api/jobs/{id}/answers` | `AnswersIn` | `Brief` | calls `ai.answers.apply_answers` then guard again |
| PATCH | `/api/jobs/{id}/rows/{row_id}` | `RowPatch` | `BriefRow` | edit sets status "edited" + source note |
| POST | `/api/jobs/{id}/finalize` | – | `Brief` | 409 if blocking questions unanswered or rows still pending |
| GET | `/api/jobs/{id}/export/{fmt}` | – | file | fmt = `pdf` \| `xlsx` \| `annotated` \| `json` \| `email` |
| POST | `/api/jobs/{id}/verify` | multipart: `artwork` (revised pdf) | `VerifyReport` | stretch |

CORS: allow `http://localhost:5173`. Vite dev proxy `/api → http://localhost:8000` (Vivek).

---

## 6. Function contracts (signatures are fixed — implement inside)

### Rahul — parsing / rules / pipeline
```python
# parsing/pdf_extract.py
def extract_artwork(pdf_path: str, job_id: str, job_dir: str) -> ArtworkModel:
    """PyMuPDF page.get_text('dict') → spans merged into line-level TextBlocks with bbox,
    font, size, color. Renders pages (render.py). Assigns panel via panels.py. elements=[]"""

# parsing/render.py
def render_pages(pdf_path: str, out_dir: str, dpi: int = 150) -> list[PageInfo]: ...

# parsing/panels.py
def detect_panels(blocks: list[TextBlock], pages: list[PageInfo]) -> dict[str, BBox]:
    """Heuristic: carton dieline split by vector lines / large gaps; fallback = split page
    into vertical thirds. Return {} if unsure (panel=None is allowed)."""

# parsing/search.py
def find_occurrences(artwork: ArtworkModel, query: str, threshold: int = 88) -> list[TextBlock]:
    """Case-insensitive fuzzy partial match (rapidfuzz.partial_ratio) over block texts,
    plus normalisation: '480g' == '480 g', curly/straight quotes, '&' == 'and'."""
def best_match(artwork: ArtworkModel, text: str) -> tuple[TextBlock | None, int]: ...

# rules/units.py
def grams_to_oz(g: float) -> float
def format_us_net_weight(g: float, pattern_example: str | None = None) -> str:
    """Return e.g. 'NET WT 21.2 OZ (1 LB 5.2 OZ) 600g'. If pattern_example (the current
    artwork string) is given, mirror its order, spacing, casing and units."""

# rules/servings.py
def parse_serving_size_g(nutrition_text: str) -> float | None   # "2/3 cup (55g)" → 55
def servings_per_container(net_g: float, serving_g: float) -> str  # → "About 11" (FDA rounding)

# rules/text_fit.py
def fit_check(old_text: str, new_text: str, bbox: BBox, font_size: float) -> dict:
    """Return {'ratio': len(new)/len(old), 'fits': bool, 'note': str}"""

# rules/ripple.py
def apply_ripple_rules(changes: list[ChangeRequest], artwork: ArtworkModel,
                       spec: SpecSheet | None) -> list[BriefRow]:
    """Deterministic rules (no LLM). See FEATURES.md §3 for the list."""

# pipeline.py
def run_analysis(job_id: str) -> Brief          # updates store status at each step
def merge_rows(*row_lists: list[BriefRow]) -> list[BriefRow]
    """De-duplicate by (element_type, overlapping bbox). Prefer email > spec > rule > inferred.
    Re-number R1..Rn."""

# verify/diff.py  (stretch)
def verify_revision(brief: Brief, old: ArtworkModel, new: ArtworkModel) -> VerifyReport
```

### Suchismita — AI
```python
# ai/llm_client.py
def call_json(system: str, user: str, schema: type[BaseModel] | type[list], *,
              temperature: float = 0.0, max_retries: int = 2) -> Any:
    """Calls provider from env, forces JSON, validates with Pydantic (TypeAdapter for lists).
    On validation error: re-ask with the error message. Logs tokens + latency."""
def call_vision_json(system: str, user: str, image_paths: list[str], schema) -> Any

# ai/element_labeler.py
def label_elements(artwork: ArtworkModel) -> list[ArtworkElement]:
    """Group blocks into semantic elements. Rules first (regex: 'Nutrition Facts',
    'INGREDIENTS:', 'NET WT', 'CONTAINS:'), LLM for the rest. Every element keeps block_ids."""

# ai/email_extractor.py
def extract_changes(email_text: str) -> list[ChangeRequest]:
    """Split email into numbered sentences, LLM extracts atomic changes. Each change
    must quote email text verbatim (checked in code: quote must be substring of email)."""

# ai/locator.py
def locate(change: ChangeRequest, artwork: ArtworkModel) -> list[ArtworkElement]:
    """1) search.find_occurrences(target_hint)  2) elements of same element_type
       3) LLM fallback with list of elements. Return ALL occurrences (front + back)."""

# ai/impact.py
def infer_impacts(changes: list[ChangeRequest], artwork: ArtworkModel,
                  existing_rows: list[BriefRow]) -> list[BriefRow]:
    """LLM reads ALL element texts + changes and lists other elements that must change
    (claims, marketing copy mentioning honey/oil, 'per container' values …).
    source_type='inferred', reason must explain the chain 'because C2 replaces honey…'."""

# ai/vision.py
def detect_imagery(page_images: list[str], keywords: list[str]) -> list[ArtworkElement]:
    """Vision LLM: find pictures related to keywords (e.g. honey drip, honey dipper, bee).
    element_type='image', approximate bbox in page pixel → converted to points."""

# ai/guard.py
def verify_rows(rows: list[BriefRow], artwork: ArtworkModel) -> list[BriefRow]:
    """For each row with current_value: best_match against artwork. score < threshold →
    verified_on_artwork=False, confidence*=0.5, add warning evidence.
    Rows with new_value None → needs_input=True."""

# ai/conflicts.py
def find_conflicts_and_gaps(changes, rows, artwork, spec) -> list[Question]:
    """Generates Questions. Deterministic templates for known gaps (see FEATURES.md §4)
    + LLM for anything else. Links related_row_ids."""

# ai/answers.py
def apply_answers(brief: Brief, answers: list[AnswerItem]) -> Brief:
    """Store answers; update linked rows (new_value, needs_input=False,
    source_type='user_answer', evidence kind='user_answer'); may create new rows
    (e.g. user says vegan claim yes → add row)."""

# ai/do_not_change.py
def build_do_not_change(artwork: ArtworkModel, rows: list[BriefRow]) -> list[DoNotChange]:
    """All elements not touched by any row. Deterministic; LLM only to write short reason."""
```

### Narayan — spec + exports
```python
# spec/reader.py
def read_spec(xlsx_path: str) -> SpecSheet:
    """Read all sheets. Detect key/value layout. Normalise keys to snake_case:
    product_name, net_weight, ingredients, allergens, serving_size, servings_per_container,
    nutrition_* , barcode/upc, tagline, claims. Keep raw_rows."""
def spec_vs_artwork(spec: SpecSheet, artwork: ArtworkModel) -> list[str]:
    """Return human-readable mismatch warnings (used in brief.warnings)."""

# export/brief_pdf.py
def render_brief_pdf(brief: Brief, artwork: ArtworkModel, out_path: str) -> str
# export/brief_xlsx.py
def render_brief_xlsx(brief: Brief, out_path: str) -> str
# export/annotate.py
def annotate_artwork(pdf_path: str, brief: Brief, out_path: str) -> str:
    """Copy of artwork with red rectangles + numbered circles (R1, R2…) at each row bbox,
    green dashed boxes for do-not-change (optional toggle), legend page at end."""
# export/agency_email.py
def render_agency_email(brief: Brief) -> str   # plain text, copy-ready
```

### Ayush — eval
```python
# eval/run_eval.py
# usage: python eval/run_eval.py --brief out.json --key eval/answer_key.json
# prints: recall of expected rows, false rows, questions asked, missing items.
```

---

## 7. LLM design (Suchismita)

- **Temperature 0**, JSON output only, schema in the prompt + Pydantic validation.
- Every prompt includes: role, the exact input, output JSON schema, 1 short example, and the rule "If unknown, return null. Never invent numbers."
- Give the LLM **IDs**, not free text, when it must point at artwork (e.g. "answer with element ids from this list"). This prevents hallucinated locations.
- Verbatim check in code: `email_quote in email_text`, `current_value` fuzzy-found on artwork.
- Cache LLM responses on disk by hash(prompt) in `data/llm_cache/` → fast, repeatable demo and lower cost.
- Budget: whole pipeline ≤ 8 LLM calls + 1–2 vision calls.

---

## 8. Error handling

- Each pipeline step wrapped in try/except → on failure: `brief.warnings.append("<step> failed: <msg>")`, continue with what we have.
- If LLM is unavailable: fall back to MOCK fixtures only if `MOCK_AI=1`; otherwise show a clear error in UI.
- Frontend shows warnings in a yellow banner.

---

## 9. Build order = phases (full rules in CLAUDE.md §3, tests in TEST.md)

| Phase | Owner | Builds | Uses until the real thing exists |
|---|---|---|---|
| P0 | Rahul | skeleton, `schemas.py`, `dev_mocks.py`, mock routes | – |
| P1 | Ayush | samples, email variants, answer key, eval, `conftest.py` | schemas only |
| P2 | Rahul | parsing, search, rules, `sample_artwork.json` | sample files from P1 |
| P3 | Suchismita | all `ai/` functions + `ai/mocks.py` | `sample_artwork.json`, `search.find_occurrences` from P2 |
| P4 (lane B) | Narayan | spec reader + exports | `dev_mocks.mock_brief()`, `sample_artwork.json` |
| P6a (lane C) | Vivek | full UI | `frontend/src/mocks/*.json` (copy of `dev_mocks` output) |
| P5 | Rahul | `pipeline.py`, real routes, exports wired, integration tests, eval ≥ 80% | everything above |
| P6b | Vivek | UI on real API, frontend tests, build | real API |
| P7 | Vivek | full QA → `qa/BUGS.md` | – |
| P8 | owners | bug fixes + regression tests | – |
| P9 | Ayush | demo video + submission; Rahul submits | – |

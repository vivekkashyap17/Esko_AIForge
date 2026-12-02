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

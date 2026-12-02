"""Pydantic models for what the LLM returns (internal to ai/). The public contract stays
`schemas.py`; these are converted to schemas.py objects in code, after checks.

Example:
    >>> RawChange(element_type="net_weight", action="replace", target_hint="480 g",
    ...           email_quote="from 480 g to 600 g", email_line=1).new_value is None
    True
"""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field

from ..schemas import ChangeAction, ElementType


class RawChange(BaseModel):
    element_type: ElementType
    action: ChangeAction
    target_hint: str
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    email_quote: str
    email_line: int = 1


class BlockLabel(BaseModel):
    block_ids: list[str]
    element_type: ElementType
    label: str


class ElementPick(BaseModel):
    element_ids: list[str] = []


class ImpactItem(BaseModel):
    element_id: str
    change_id: str
    reason: str
    new_value: Optional[str] = None
    confidence: float = Field(default=0.6, ge=0, le=1)


class ImageHit(BaseModel):
    page: int = 0
    label: str
    keyword: str
    x0: float = Field(ge=0, le=1)        # fractions of the image width / height
    y0: float = Field(ge=0, le=1)
    x1: float = Field(ge=0, le=1)
    y1: float = Field(ge=0, le=1)
    confidence: float = Field(default=0.5, ge=0, le=1)


class ExtraQuestion(BaseModel):
    kind: str = "missing_info"
    text: str
    why: str
    options: list[str] = []
    related_row_ids: list[str] = []
    blocking: bool = True

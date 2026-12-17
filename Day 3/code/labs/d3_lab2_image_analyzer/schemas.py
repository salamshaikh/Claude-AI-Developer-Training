"""Lab 2 - JSON contracts of the image analyzer."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ImageKind = Literal["receipt_or_invoice", "screenshot", "chart", "table", "photo", "diagram", "other"]


class ExtractedField(BaseModel):
    name: str
    value: str


class TableData(BaseModel):
    headers: list[str]
    rows: list[list[str]]


class ImageAnalysis(BaseModel):
    image_kind: ImageKind
    description: str = Field(description="2-4 sentences for someone who cannot see the image")
    visible_text: list[str] = Field(description="Important text lines exactly as shown (max 15)")
    fields: list[ExtractedField] = Field(description="Business facts: IDs, amounts, dates, names, statuses")
    tables: list[TableData]
    issues_or_alerts: list[str] = Field(description="Errors, warnings, anomalies, policy concerns")
    quality: Literal["good", "partly_readable", "unreadable"]
    contains_personal_data: bool


class ImageAnswer(BaseModel):
    question: str
    answer: str
    answer_found: bool
    based_on: list[str] = Field(description="Which visible elements support the answer")


class ImageReport(BaseModel):
    file_name: str
    media_type: str
    width: int
    height: int
    estimated_image_tokens: int
    analysis: ImageAnalysis
    answers: list[ImageAnswer] = []
    business_checks: list[str] = []

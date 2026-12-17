"""Lab 1 - the JSON contracts of the PDF analyzer (what the API and CLI return)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class KeyField(BaseModel):
    name: str = Field(description="e.g. 'Invoice number', 'Effective date', 'Total'")
    value: str
    page: int | None


class Party(BaseModel):
    name: str
    role: str = Field(description="e.g. supplier, customer, employer, author")


class DocumentInsights(BaseModel):
    document_type: Literal["invoice", "contract", "proposal", "policy", "technical_documentation",
                           "hr_form", "report", "other"]
    title: str
    summary: str = Field(description="At most 120 words")
    sections: list[str] = Field(description="Main headings in order")
    parties: list[Party]
    key_fields: list[KeyField] = Field(description="The 5-12 most important facts: IDs, amounts, dates, limits")
    dates: list[KeyField]
    action_items: list[str]
    risks: list[str]
    contains_personal_data: bool


class Source(BaseModel):
    n: int
    document: str | None
    pages: str | None
    quote: str


class QAResult(BaseModel):
    question: str
    answer: str
    sources: list[Source]
    grounded: bool = Field(description="False if no citation supports the answer")


class AnalysisReport(BaseModel):
    file_name: str
    pages: int
    scanned: bool
    insights: DocumentInsights
    qa: list[QAResult] = []
    tokens: dict[str, int] = {}

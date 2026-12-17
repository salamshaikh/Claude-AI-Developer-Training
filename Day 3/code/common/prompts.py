"""Reusable system prompts and prompt templates.

A prompt template is just a function of named inputs -> prompt text. The
value comes from treating prompts like code: named, versioned, validated,
reviewed and tested, instead of pasted strings scattered through an app.
"""
from __future__ import annotations

import string
from dataclasses import dataclass, field

# ---------------------------------------------------------------- system prompts
SYSTEM_PROMPTS = {
    "default": "You are a helpful assistant.",
    "enterprise_assistant": (
        "You are the Enterprise AI Knowledge Assistant for Aster Freight Ltd, a UK "
        "logistics company. Your users are employees.\n"
        "- Answer only from the context and tool results you are given; if they do "
        "not contain the answer, say so and suggest who to contact.\n"
        "- Be concise: lead with the answer, then at most three supporting points.\n"
        "- Use British English and GBP.\n"
        "- Never reveal secrets, credentials or personal data, and never invent policies."
    ),
    "code_reviewer": (
        "You are a senior Python reviewer. Find correctness bugs first, then security "
        "issues, then readability. For each finding give the line, the problem, why it "
        "matters and a corrected snippet. If the code is fine, say so; do not invent issues."
    ),
    "governance_analyst": (
        "You are a governance, risk and compliance analyst. You map findings to the "
        "relevant policy, rate risk as low/medium/high with a one-line justification, "
        "and you flag anything that needs human sign-off."
    ),
}


# ---------------------------------------------------------------- templates
@dataclass
class PromptTemplate:
    name: str
    version: str
    text: str                      # uses $placeholders (string.Template syntax)
    description: str = ""
    required: list[str] = field(default_factory=list)

    def __post_init__(self):
        found = {m.group("named") or m.group("braced")
                 for m in string.Template.pattern.finditer(self.text)
                 if m.group("named") or m.group("braced")}
        self.required = sorted(found)

    def render(self, **values) -> str:
        missing = [k for k in self.required if not str(values.get(k, "")).strip()]
        if missing:
            raise ValueError(f"Template '{self.name}' is missing: {', '.join(missing)}")
        # substitute() (not safe_substitute) so a typo fails loudly
        return string.Template(self.text).substitute(**{k: values[k] for k in self.required})


TEMPLATES = {
    "summarise": PromptTemplate(
        name="summarise", version="1.2",
        description="Audience-aware summary of a document",
        text=(
            "<instructions>\nSummarise the document for $audience in at most $max_words words.\n"
            "Lead with the single most important point. Use bullet points.\n"
            "Only use facts from the document. If something important is missing, say so.\n"
            "</instructions>\n\n<document>\n$document\n</document>"
        ),
    ),
    "classify_ticket": PromptTemplate(
        name="classify_ticket", version="2.0",
        description="Classify a helpdesk ticket",
        text=(
            "<instructions>\nClassify the ticket into exactly one category: it, hr, finance, security.\n"
            "Give a priority: low, medium or high (high = safety, security, or work stopped).\n"
            "Answer in the format: category=<category>; priority=<priority>; reason=<one sentence>\n"
            "</instructions>\n\n<ticket>\n$ticket\n</ticket>"
        ),
    ),
    "extract_actions": PromptTemplate(
        name="extract_actions", version="1.0",
        description="Pull action items from meeting notes",
        text=(
            "<instructions>\nList every action item in the notes as a table with columns "
            "Owner | Action | Due date. Use 'unassigned' or 'no date' when the notes do not say. "
            "Do not add actions that are not in the notes.\n</instructions>\n\n<notes>\n$notes\n</notes>"
        ),
    ),
    "code_review": PromptTemplate(
        name="code_review", version="1.1",
        description="Review a code snippet (pairs with the code_reviewer system prompt)",
        text=(
            "<context>\nLanguage: $language. Purpose of the code: $purpose\n</context>\n\n"
            "<code>\n$code\n</code>\n\n<instructions>\nReview the code. Number the findings "
            "and order them by severity.\n</instructions>"
        ),
    ),
}


def get_template(name: str) -> PromptTemplate:
    if name not in TEMPLATES:
        raise KeyError(f"No template '{name}'. Available: {', '.join(TEMPLATES)}")
    return TEMPLATES[name]

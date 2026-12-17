"""Demo 41 - Content-generation app: one engine, many reusable, versioned templates.

Kinds: email, proposal, training_description, meeting_summary, marketing, tech_doc
Run:   python -m demos.lesson8.d41_content_generation --kind email
       python -m demos.lesson8.d41_content_generation --all
"""
import argparse
from pathlib import Path

from common import config
from common.claude import ask, banner
from common.prompts import PromptTemplate

BRAND = ("Voice: Aster Freight Ltd - plain, confident British English; no hype words "
         "('revolutionary', 'game-changing'); no promises we cannot keep; no invented statistics.")

TEMPLATES = {
    "email": PromptTemplate("pro_email", "1.0",
        "<brand>$brand</brand>\n<facts>\n$facts\n</facts>\n<instructions>Write a professional email to "
        "$audience. Goal: $goal. Max 150 words. Include a subject line. Use only the facts given; mark "
        "anything missing as [TBC].</instructions>"),
    "proposal": PromptTemplate("proposal_section", "1.0",
        "<brand>$brand</brand>\n<facts>\n$facts\n</facts>\n<instructions>Draft the 'Proposed approach' "
        "and 'Commercials' sections of a business proposal for $audience. Goal: $goal. Headings + short "
        "paragraphs, max 300 words.</instructions>"),
    "training_description": PromptTemplate("course_blurb", "1.0",
        "<brand>$brand</brand>\n<facts>\n$facts\n</facts>\n<instructions>Write a course catalogue entry for "
        "$audience: title, 60-word summary, 5 learning outcomes starting with a verb, prerequisites, "
        "duration. Goal: $goal.</instructions>"),
    "meeting_summary": PromptTemplate("meeting_summary", "1.0",
        "<brand>$brand</brand>\n<transcript>\n$facts\n</transcript>\n<instructions>Summarise for $audience: "
        "decisions, actions (owner, due date), risks. Goal: $goal. Never invent owners or dates.</instructions>"),
    "marketing": PromptTemplate("linkedin_post", "1.0",
        "<brand>$brand</brand>\n<facts>\n$facts\n</facts>\n<instructions>Write a LinkedIn post for "
        "$audience. Goal: $goal. Max 120 words, one call to action, at most 2 hashtags.</instructions>"),
    "tech_doc": PromptTemplate("runbook", "1.0",
        "<brand>$brand</brand>\n<facts>\n$facts\n</facts>\n<instructions>Write a runbook section for "
        "$audience: purpose, prerequisites, numbered steps, rollback, how to verify. Goal: $goal. "
        "Markdown.</instructions>"),
}

EXAMPLES = {
    "email": dict(audience="Linden Pharma's logistics manager", goal="apologise for 2 late deliveries and explain the fix",
                  facts="WMS rate-limit errors on Thu 11 Dec delayed 6 orders; 2 missed the 15:00 slot. "
                        "Integration fix (back-off and retry limits) ships Fri 19 Dec. Contact: Ben Carter."),
    "proposal": dict(audience="Corvo Foods", goal="win a 12-month chilled pallet contract",
                     facts="30 pallets/week from Feb 2027, 2-8C, Manchester to Leeds/Liverpool. "
                           "Rate card Zone B 251-500kg GBP 53/pallet. Temperature logging every 5 min."),
    "training_description": dict(audience="Aster developers", goal="drive sign-ups",
                                 facts="Course: Claude API for document processing. 1 day, virtual. Needs Python. "
                                       "Covers PDFs, images, extraction, FastAPI chatbots."),
    "meeting_summary": dict(audience="attendees and Legal", goal="clear actions",
                            facts=Path(config.SAMPLES_DIR, "meeting_transcript.txt").read_text(encoding="utf-8")),
    "marketing": dict(audience="UK pharma supply-chain managers", goal="announce temperature-controlled pallet service",
                      facts="New 2-8C pallet service from Manchester DC from Feb 2027. Live temperature tracking."),
    "tech_doc": dict(audience="integration developers on call", goal="handle WMS 429 errors safely",
                     facts="WMS API returns 429 with Retry-After seconds. Max 5 retries. Never retry 400s. "
                           "Dispatch needs an idempotency key. Maintenance Sundays 02:00-04:00."),
}

ap = argparse.ArgumentParser()
ap.add_argument("--kind", choices=TEMPLATES, default="email")
ap.add_argument("--all", action="store_true")
args = ap.parse_args()
for kind in (TEMPLATES if args.all else [args.kind]):
    t = TEMPLATES[kind]
    banner(f"{kind}  (template {t.name} v{t.version})")
    print(ask(t.render(brand=BRAND, **EXAMPLES[kind]),
              system="You are Aster Freight's communications writer."))

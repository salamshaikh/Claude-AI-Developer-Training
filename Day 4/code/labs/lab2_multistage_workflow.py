"""Lab 2 - Multi-stage AI workflow: business document -> final report.

Run:   python -m labs.lab2_multistage_workflow                       (sample report)
       python -m labs.lab2_multistage_workflow path/to/document.txt

Stage 1  accept    : load + validate the document (no AI)
Stage 2  extract   : facts -> JSON (schema-constrained)
Stage 3  summarise : extracted facts -> short executive summary (text)
Stage 4  insights  : facts + summary -> risks/opportunities/recommendations (JSON)
Stage 5  report    : everything -> final Markdown report saved to disk

Each stage is a separate function with its own prompt, so you can test,
swap models, retry or cache any one of them independently.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

from pydantic import BaseModel, Field, ValidationError

from common.claude import banner, check_stop, safe_call, text_of
from common.config import DATA_DIR, MODEL

MIN_WORDS, MAX_WORDS = 50, 50_000
TOTALS = {"in": 0, "out": 0, "calls": 0}


# ------------------------------------------------------------------ schemas
class Metric(BaseModel):
    name: str
    value: str
    period: str = Field(description="e.g. 'Q3 2026' or 'unknown'")


class Extraction(BaseModel):
    document_title: str
    organisation: str
    metrics: list[Metric]
    issues: list[str]
    decisions_requested: list[str]
    deadlines: list[str]
    people_or_teams: list[str]


class Insight(BaseModel):
    statement: str
    evidence: str = Field(description="Exact figure or phrase from the extracted facts")
    confidence: str = Field(description="high, medium or low")


class Insights(BaseModel):
    risks: list[Insight]
    opportunities: list[Insight]
    recommendations: list[Insight]
    missing_information: list[str]


def call(stage: str, **params):
    start = time.time()
    response = safe_call(**params)
    check_stop(response)
    TOTALS["in"] += response.usage.input_tokens
    TOTALS["out"] += response.usage.output_tokens
    TOTALS["calls"] += 1
    print(f"[{stage}] {response.usage.input_tokens} in / {response.usage.output_tokens} out, "
          f"{time.time() - start:.1f}s")
    return response


def json_call(stage: str, model_cls: type[BaseModel], system: str, prompt: str) -> BaseModel:
    """Schema-constrained call + Pydantic validation, with one repair retry."""
    schema = model_cls.model_json_schema()
    messages = [{"role": "user", "content": prompt}]
    for attempt in (1, 2):
        r = call(stage, system=system, messages=messages,
                 output_config={"format": {"type": "json_schema", "schema": _strict(schema)}})
        raw = text_of(r)
        try:
            return model_cls.model_validate_json(raw)
        except ValidationError as err:
            if attempt == 2:
                raise
            print(f"[{stage}] validation failed, retrying once: {err.errors()[0]['msg']}")
            messages += [{"role": "assistant", "content": raw},
                         {"role": "user", "content": f"That JSON failed validation: {err}. Return corrected JSON."}]


def _strict(schema: dict) -> dict:
    """Structured outputs need additionalProperties:false and every key required."""
    def fix(node):
        if isinstance(node, dict):
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"])
            for v in node.values():
                fix(v)
        elif isinstance(node, list):
            for v in node:
                fix(v)
        return node
    return fix(json.loads(json.dumps(schema)))


# ------------------------------------------------------------------ stages
def stage1_accept(path: Path) -> str:
    banner("STAGE 1 - accept document")
    if not path.exists() or path.suffix.lower() not in {".txt", ".md"}:
        raise SystemExit(f"Need an existing .txt or .md file, got: {path}")
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    words = len(text.split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        raise SystemExit(f"Document has {words} words; expected {MIN_WORDS}-{MAX_WORDS}.")
    print(f"Loaded {path.name}: {words} words")
    return text


def stage2_extract(doc: str) -> Extraction:
    banner("STAGE 2 - extract important information")
    facts = json_call("extract", Extraction,
                      system="You extract facts from business documents. Copy figures exactly. "
                             "Never infer facts that are not written in the document.",
                      prompt=f"<document>\n{doc}\n</document>\nExtract the key facts.")
    print(f"{len(facts.metrics)} metrics, {len(facts.issues)} issues, "
          f"{len(facts.decisions_requested)} decisions, {len(facts.deadlines)} deadlines")
    return facts


def stage3_summarise(facts: Extraction) -> str:
    banner("STAGE 3 - summarise the extracted information")
    r = call("summarise", system="You write crisp executive summaries.",
             messages=[{"role": "user", "content":
                        f"<facts>\n{facts.model_dump_json(indent=2)}\n</facts>\n"
                        "Write a 4-sentence executive summary using only these facts."}])
    summary = text_of(r)
    print(summary)
    return summary


def stage4_insights(facts: Extraction, summary: str) -> Insights:
    banner("STAGE 4 - generate structured insights")
    ins = json_call("insights", Insights,
                    system="You are a management consultant. Every insight must cite evidence "
                           "from the facts. Mark confidence honestly; list what is missing.",
                    prompt=f"<facts>\n{facts.model_dump_json()}\n</facts>\n<summary>\n{summary}\n</summary>\n"
                           "Give 2-4 risks, 1-3 opportunities and 3-5 prioritised recommendations.")
    print(f"{len(ins.risks)} risks, {len(ins.opportunities)} opportunities, "
          f"{len(ins.recommendations)} recommendations")
    return ins


def stage5_report(facts: Extraction, summary: str, ins: Insights, out_path: Path) -> Path:
    banner("STAGE 5 - produce the final report")
    r = call("report", system="You format management reports in clean Markdown.",
             messages=[{"role": "user", "content":
                        f"<facts>{facts.model_dump_json()}</facts>\n<summary>{summary}</summary>\n"
                        f"<insights>{ins.model_dump_json()}</insights>\n"
                        "Write the report with sections: Executive summary, Key metrics (table), "
                        "Issues, Risks, Opportunities, Recommendations (numbered, with evidence), "
                        "Decisions required, Information gaps. Do not add new facts."}])
    report = text_of(r)
    footer = (f"\n\n---\n_Generated by the Lab 2 workflow with {MODEL}: {TOTALS['calls']} API calls, "
              f"{TOTALS['in']} input / {TOTALS['out']} output tokens. AI-generated: review before use._\n")
    out_path.write_text(report + footer, encoding="utf-8")
    print(f"Report saved to {out_path.resolve()}")
    return out_path


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(DATA_DIR) / "business_report.txt"
    doc = stage1_accept(path)
    facts = stage2_extract(doc)
    summary = stage3_summarise(facts)
    ins = stage4_insights(facts, summary)
    stage5_report(facts, summary, ins, Path("lab2_report.md"))
    print(f"\nTotal: {TOTALS['calls']} calls, {TOTALS['in']} in / {TOTALS['out']} out tokens")


if __name__ == "__main__":
    main()

"""Demo 42 - Summarisation app: plain, executive, key points and STRUCTURED meeting summaries,
plus a length check that switches to chunked (map-reduce) summarising for long inputs.

Run:  python -m demos.lesson8.d42_summarization [--style executive|key_points|plain|meeting] [file.txt]
"""
import argparse
from pathlib import Path

from pydantic import BaseModel, Field

from common import config
from common.claude import ask, banner, count_tokens
from common.extraction import extract, to_pretty_json

STYLES = {
    "plain": "Summarise in one paragraph of at most 100 words.",
    "executive": "Write an executive summary: one-sentence bottom line, then 3 bullets "
                 "(impact, decision needed, next step). Max 90 words.",
    "key_points": "List the 5 most important points as bullets, most important first. Max 15 words each.",
}


class Action(BaseModel):
    owner: str
    action: str
    due: str | None = Field(description="As stated, or null if no date was given")


class MeetingSummary(BaseModel):
    title: str
    date: str | None
    decisions: list[str]
    actions: list[Action]
    risks: list[str]
    numbers_mentioned: list[str]


def summarise(text: str, style: str, chunk_chars: int = 12_000) -> str:
    tokens = count_tokens([{"role": "user", "content": text}])
    if len(text) <= chunk_chars:
        return ask(f"<text>\n{text}\n</text>\n\n{STYLES[style]}")
    print(f"(long input: {tokens:,} tokens -> summarising {len(text) // chunk_chars + 1} chunks first)")
    notes = [ask(f"<part>\n{text[i:i + chunk_chars]}\n</part>\n\nList the key facts in this part as bullets.")
             for i in range(0, len(text), chunk_chars)]
    return ask("<notes>\n" + "\n".join(notes) + f"\n</notes>\n\nThese are notes from one long document. {STYLES[style]}")


ap = argparse.ArgumentParser()
ap.add_argument("--style", choices=[*STYLES, "meeting"], default="meeting")
ap.add_argument("file", nargs="?", default=str(Path(config.SAMPLES_DIR, "meeting_transcript.txt")))
args = ap.parse_args()
text = Path(args.file).read_text(encoding="utf-8")
banner(f"{args.style} summary of {Path(args.file).name}")
if args.style == "meeting":
    summary, _ = extract(MeetingSummary, [{"type": "text", "text": f"<transcript>\n{text}\n</transcript>"}],
                         "Summarise this meeting. Only include actions someone explicitly agreed to.")
    print(to_pretty_json(summary))
else:
    print(summarise(text, args.style))

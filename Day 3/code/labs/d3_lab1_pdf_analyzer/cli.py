"""Lab 1 - command-line front end.

Run from code/:
  python -m labs.d3_lab1_pdf_analyzer.cli data/samples/contract_msa_brightwave.pdf
  python -m labs.d3_lab1_pdf_analyzer.cli my.pdf --ask "When does it start?" --ask "What is the fee?"
  python -m labs.d3_lab1_pdf_analyzer.cli my.pdf --json out.json        (save the full report)
  python -m labs.d3_lab1_pdf_analyzer.cli my.pdf --chat                 (ask questions interactively)
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from common.claude import banner
from common.documents import DocumentError
from common.extraction import ExtractionFailed
from labs.d3_lab1_pdf_analyzer.analyzer import PdfAnalyzer


def print_report(report) -> None:
    ins = report.insights
    banner(f"{report.file_name}  |  {report.pages} page(s)  |  {ins.document_type}"
           + ("  |  SCANNED (no citations)" if report.scanned else ""))
    print(f"Title: {ins.title}\n\nSummary: {ins.summary}\n")
    print("Sections:", " | ".join(ins.sections) or "-")
    print("Parties: ", "; ".join(f"{p.name} ({p.role})" for p in ins.parties) or "-")
    print("\nKey fields:")
    for f in ins.key_fields:
        print(f"  - {f.name}: {f.value}" + (f"  (p.{f.page})" if f.page else ""))
    if ins.dates:
        print("Dates:\n" + "\n".join(f"  - {d.name}: {d.value}" for d in ins.dates))
    for title, items in [("Actions", ins.action_items), ("Risks", ins.risks)]:
        if items:
            print(f"{title}:\n" + "\n".join(f"  - {i}" for i in items))
    print(f"Personal data: {'YES - handle under data-protection policy' if ins.contains_personal_data else 'no'}")
    for qa in report.qa:
        print_qa(qa)
    print(f"\nTokens: {report.tokens}")


def print_qa(qa) -> None:
    banner(f"Q: {qa.question}")
    print(qa.answer)
    for s in qa.sources:
        print(f"  [{s.n}] {s.document} p.{s.pages}: \"{s.quote[:120]}\"")
    if not qa.grounded:
        print("  (no citation supports this answer: treat with care)")


def main() -> int:
    ap = argparse.ArgumentParser(description="Intelligent PDF Analyzer (Claude)")
    ap.add_argument("pdf")
    ap.add_argument("--ask", action="append", default=[], help="question (repeatable)")
    ap.add_argument("--json", help="write the full JSON report to this file")
    ap.add_argument("--chat", action="store_true", help="ask questions interactively after the analysis")
    args = ap.parse_args()
    path = Path(args.pdf)
    try:
        analyzer = PdfAnalyzer(path.read_bytes(), path.name)
        report = analyzer.analyse(args.ask)
    except FileNotFoundError:
        print(f"File not found: {path}"); return 2
    except DocumentError as err:
        print(f"Cannot analyse {path.name}: {err}"); return 2
    except ExtractionFailed as err:
        print(f"Claude's output did not validate ({err}). Raw output saved to extraction_error.txt")
        Path("extraction_error.txt").write_text(err.raw, encoding="utf-8"); return 1
    print_report(report)
    if args.json:
        Path(args.json).write_text(report.model_dump_json(indent=2), encoding="utf-8")
        print(f"Report written to {args.json}")
    if args.chat:
        while (q := input("\nQuestion (blank to quit): ").strip()):
            print_qa(analyzer.ask(q))
    return 0


if __name__ == "__main__":
    sys.exit(main())

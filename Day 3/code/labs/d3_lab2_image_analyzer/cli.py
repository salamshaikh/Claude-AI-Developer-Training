"""Lab 2 - command-line front end.

Run from code/:
  python -m labs.d3_lab2_image_analyzer.cli data/samples/receipt_hotel.png --profile receipt
  python -m labs.d3_lab2_image_analyzer.cli data/samples/wms_error_screenshot.png --ask "Which order failed?"
  python -m labs.d3_lab2_image_analyzer.cli data/samples/rate_card_table.png --profile table --json out.json
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from common.claude import banner
from common.documents import DocumentError
from common.extraction import ExtractionFailed
from labs.d3_lab2_image_analyzer.analyzer import PROFILES, ImageAnalyzer


def main() -> int:
    ap = argparse.ArgumentParser(description="Multimodal Image Analyzer (Claude)")
    ap.add_argument("image")
    ap.add_argument("--profile", choices=PROFILES, default="auto")
    ap.add_argument("--ask", action="append", default=[])
    ap.add_argument("--json")
    args = ap.parse_args()
    path = Path(args.image)
    try:
        report = ImageAnalyzer(path.read_bytes(), path.name).report(args.profile, args.ask)
    except FileNotFoundError:
        print(f"File not found: {path}"); return 2
    except DocumentError as err:
        print(f"Cannot analyse {path.name}: {err}"); return 2
    except ExtractionFailed as err:
        print(f"Output did not validate: {err}"); return 1
    a = report.analysis
    banner(f"{report.file_name} | {report.width}x{report.height} | ~{report.estimated_image_tokens:,} tokens "
           f"| {a.image_kind} | quality {a.quality}")
    print(a.description)
    print("\nFields:\n" + ("\n".join(f"  - {f.name}: {f.value}" for f in a.fields) or "  -"))
    for t in a.tables:
        print("\nTable: " + " | ".join(t.headers))
        for row in t.rows:
            print("       " + " | ".join(row))
    if a.issues_or_alerts:
        print("\nIssues:\n" + "\n".join("  - " + i for i in a.issues_or_alerts))
    for ans in report.answers:
        print(f"\nQ: {ans.question}\nA: {ans.answer}" + ("" if ans.answer_found else "  (not visible in image)"))
    if report.business_checks:
        print("\nBusiness checks:\n" + "\n".join("  - " + c for c in report.business_checks))
    if args.json:
        Path(args.json).write_text(report.model_dump_json(indent=2), encoding="utf-8")
        print(f"\nReport written to {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

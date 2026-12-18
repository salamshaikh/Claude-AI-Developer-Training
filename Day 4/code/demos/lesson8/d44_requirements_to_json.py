"""Demo 44 - Identify business requirements in unstructured text and convert them to JSON,
then validate with Python and produce a list of follow-up questions.

Run:  python -m demos.lesson8.d44_requirements_to_json [file.txt]
"""
import sys
from datetime import date
from pathlib import Path

from common import config
from common.claude import banner
from common.extraction import TrainingRequirements, extract, to_pretty_json

path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(config.SAMPLES_DIR, "training_request_email.txt"))
req, usage = extract(TrainingRequirements,
                     [{"type": "text", "text": f"<request>\n{path.read_text(encoding='utf-8')}\n</request>"}],
                     "Identify the business requirements. Separate must-haves from nice-to-haves.")
banner("Requirements JSON")
print(to_pretty_json(req))

banner("Validation")
issues = []
if req.deadline and req.deadline <= date.today():
    issues.append(f"deadline {req.deadline} is not in the future")
if req.budget_gbp is not None and req.audience_size:
    per_head = req.budget_gbp / req.audience_size
    print(f"Budget per participant: GBP {per_head:,.0f}")
    if per_head < 300:
        issues.append("budget below GBP 300 per participant: flag to sales")
if not req.must_haves:
    issues.append("no must-haves found: check the source")
print("\n".join("- " + i for i in issues) or "No issues.")
print("\nFollow-up questions for the requester:\n" + "\n".join("- " + q for q in req.open_questions))

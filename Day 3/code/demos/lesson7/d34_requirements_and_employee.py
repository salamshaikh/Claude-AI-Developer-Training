"""Demo 34 - Extract training requirements (email + proposal) and employee information (HR form).

Run:  python -m demos.lesson7.d34_requirements_and_employee
"""
from pathlib import Path

from common import config
from common.claude import banner
from common.documents import load_file, pdf_block, text_document_block
from common.extraction import EmployeeRecord, TrainingRequirements, extract, to_pretty_json

banner("Training requirements from an email")
email = Path(config.SAMPLES_DIR, "training_request_email.txt").read_text(encoding="utf-8")
req, _ = extract(TrainingRequirements, [text_document_block(email, title="email")],
                 "Extract the training requirements. In open_questions list what a training provider "
                 "would still need to ask.")
print(to_pretty_json(req))

banner("Training requirements from a proposal PDF (same schema)")
prop = load_file(Path(config.SAMPLES_DIR, "proposal_training_bluepeak.pdf"))
req2, _ = extract(TrainingRequirements, [pdf_block(prop)],
                  "Extract the client's training requirements stated in this proposal.")
print(to_pretty_json(req2))

banner("Employee record from an HR form (personal data: handle with care)")
emp, _ = extract(EmployeeRecord, [pdf_block(load_file(Path(config.SAMPLES_DIR, "new_starter_form.pdf")))],
                 "Extract the new starter's details.")
print(to_pretty_json(emp))
print("\nPrivacy: this is personal data. Store only what you need, log IDs not contents, and\n"
      "check that your Anthropic data-retention settings match your organisation's policy.")

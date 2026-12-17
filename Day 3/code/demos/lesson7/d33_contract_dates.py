"""Demo 33 - Identify important dates in a contract, including dates you must CALCULATE.

The contract says "90 days' notice before the end of the term"; the deadline is not printed.
We ask Claude to compute it AND recompute it in Python, because date arithmetic is a classic
place for model errors.

Run:  python -m demos.lesson7.d33_contract_dates
"""
from datetime import date, timedelta
from pathlib import Path

from common import config
from common.claude import banner
from common.documents import load_file, pdf_block
from common.extraction import ContractSummary, extract, to_pretty_json

data = load_file(Path(config.SAMPLES_DIR, "contract_msa_brightwave.pdf"))
summary, _ = extract(ContractSummary, [pdf_block(data, title="MSA-2026-031")],
                     "Extract the contract summary. key_dates must include: effective date, end of initial "
                     "term, last day to give non-renewal notice, earliest date termination for convenience "
                     "can be notified, and the annual fee review date. Mark each as stated or calculated.")
banner("Contract summary")
print(to_pretty_json(summary))

banner("Python check of the renewal-notice deadline")
term_end = date(2028, 12, 31)                       # clause 2.1, read by a human for this demo
deadline = term_end - timedelta(days=90)
print(f"Initial term ends {term_end}; 90 days before is {deadline}.")
model = next((k for k in summary.key_dates if "notice" in k.label.lower() and "renew" in k.label.lower()), None)
if model:
    print(f"Model said {model.on} ({model.how_derived}) ->", "MATCH" if model.on == deadline else "MISMATCH: review")
print("Lesson: let the model find the clause; let code do the arithmetic you will rely on.")

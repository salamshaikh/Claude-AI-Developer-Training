"""Demo 5.6 - A basic, repeatable prompt evaluation framework.

Run:  python -m demos.lesson5.d12_eval_framework

  * Test cases live in data/eval_cases.json (input + expected labels).
  * Each prompt VERSION is run against every case.
  * Code-based graders score exact, objective things (format, label match).
  * Results are saved to eval_results.csv so you can compare runs over time.

Rule of thumb: never change a production prompt without re-running its evals.
"""
import csv
import json
import re

from common.claude import banner, create_message, text_of
from common.config import DATA_DIR
from common.prompts import PromptTemplate, get_template

cases = json.load(open(f"{DATA_DIR}/eval_cases.json", encoding="utf-8"))

PROMPTS = {
    "classify_v1": PromptTemplate(name="classify_v1", version="1.0",
                                  text="Classify this ticket (it/hr/finance/security) and priority: $ticket"),
    "classify_v2": get_template("classify_ticket"),
}
LINE = re.compile(r"category=(\w+);\s*priority=(\w+)", re.I)


def grade(output: str, case: dict) -> dict:
    m = LINE.search(output)
    fmt = bool(m)
    cat = fmt and m.group(1).lower() == case["expected_category"]
    pri = fmt and m.group(2).lower() == case["expected_priority"]
    return {"format_ok": fmt, "category_ok": bool(cat), "priority_ok": bool(pri)}


rows = []
for name, tpl in PROMPTS.items():
    for case in cases:
        r = create_message(messages=[{"role": "user", "content": tpl.render(ticket=case["input"])}],
                           max_tokens=300)
        out = text_of(r)
        rows.append({"prompt": name, "case": case["id"], **grade(out, case),
                     "output_tokens": r.usage.output_tokens, "output": out.replace("\n", " ")[:200]})

banner("SCORES")
for name in PROMPTS:
    mine = [r for r in rows if r["prompt"] == name]
    n = len(mine)
    f = sum(r["format_ok"] for r in mine)
    c = sum(r["category_ok"] for r in mine)
    p = sum(r["priority_ok"] for r in mine)
    print(f"{name:<12} format {f}/{n}  category {c}/{n}  priority {p}/{n}")

with open("eval_results.csv", "w", newline="", encoding="utf-8") as fh:
    writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
print("\nDetailed results written to eval_results.csv")

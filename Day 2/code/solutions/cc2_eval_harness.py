"""Reference solution - Coding challenge 2: eval harness over data/eval_cases.json.

Run:  python -m solutions.cc2_eval_harness
"""
from __future__ import annotations

import csv
import json
import re

from common.claude import check_stop, safe_call, text_of
from common.config import DATA_DIR

VERSIONS = {
    "v1_zero_shot": "Classify this ticket (it/hr/finance/security) and its priority: {t}",
    "v2_spec": (
        "<instructions>Classify the ticket. Categories: it, hr, finance, security.\n"
        "Priority: low, medium, high (high = security risk or work stopped).\n"
        "Reply with ONLY: category=<c>; priority=<p></instructions>\n<ticket>{t}</ticket>"
    ),
}
LINE = re.compile(r"category=(\w+);\s*priority=(\w+)", re.I)


def score(output: str, case: dict) -> tuple[bool, bool]:
    m = LINE.search(output)
    if not m:
        return False, False
    return (m.group(1).lower() == case["expected_category"],
            m.group(2).lower() == case["expected_priority"])


def main() -> None:
    cases = json.load(open(f"{DATA_DIR}/eval_cases.json", encoding="utf-8"))
    rows = []
    for name, template in VERSIONS.items():
        for case in cases:
            r = safe_call(messages=[{"role": "user", "content": template.format(t=case["input"])}],
                          max_tokens=300)
            check_stop(r)
            out = text_of(r)
            cat_ok, pri_ok = score(out, case)
            rows.append({"version": name, "case": case["id"], "category_ok": cat_ok,
                         "priority_ok": pri_ok, "exact": cat_ok and pri_ok,
                         "output": out.replace("\n", " ")[:200]})

    for name in VERSIONS:
        mine = [r for r in rows if r["version"] == name]
        print(f"{name:<14} exact {sum(r['exact'] for r in mine)}/{len(mine)}")

    wrong_both = sorted({r["case"] for r in rows if not r["exact"]}
                        - {r["case"] for r in rows if r["exact"]})
    print("Cases both versions got wrong:", ", ".join(wrong_both) or "none")

    with open("cc2_eval_results.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("Saved cc2_eval_results.csv")


if __name__ == "__main__":
    main()

"""Demo 4.5 - Reusable prompt templates.

Run:  python -m demos.lesson4.d05_templates

One template, many inputs. Templates are versioned and validated: a missing
variable raises an error before you spend tokens.
"""
from common.claude import ask, banner
from common.config import DATA_DIR
from common.prompts import get_template

report = open(f"{DATA_DIR}/business_report.txt", encoding="utf-8").read()
tpl = get_template("summarise")
print(f"Template '{tpl.name}' v{tpl.version} needs: {tpl.required}")

for audience, words in [("the board", 60), ("warehouse supervisors", 80)]:
    banner(f"AUDIENCE: {audience}")
    print(ask(tpl.render(document=report, audience=audience, max_words=words)))

# banner("VALIDATION: forgetting a variable")
try:
    print(ask(tpl.render(document=report, audience="HR", max_words=40)))
except ValueError as err:
    print("Caught before any API call:", err)

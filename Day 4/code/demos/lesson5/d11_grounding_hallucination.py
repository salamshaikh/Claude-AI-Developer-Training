"""Demo 5.5 - Hallucination risk versus grounded responses.

Run:  python -m demos.lesson5.d11_grounding_hallucination

The question asks for something the model cannot know (a fictional company's
internal figures). Ungrounded, a model may refuse, hedge or, worse, produce a
plausible-sounding answer. Grounded, we supply the source, require quotes,
and give explicit permission to say "not in the document".
"""
from common.claude import ask, banner
from common.config import DATA_DIR

report = open(f"{DATA_DIR}/business_report.txt", encoding="utf-8").read()
QUESTION = "What was Aster Freight's Q3 net profit margin, and how many drivers left in Q3?"

banner("UNGROUNDED")
print(ask(QUESTION))

banner("GROUNDED, WITH PERMISSION TO SAY 'I DON'T KNOW'")
print(ask(f"""<document>
{report}
</document>

<question>{QUESTION}</question>

<instructions>
1. Answer ONLY from the document.
2. For each part of the question, first copy the exact supporting sentence into <quote> tags,
   then answer. If no sentence supports it, write <quote>none</quote> and say
   "Not stated in the document".
3. End with <missing_information>: what data would be needed to answer fully.
</instructions>"""))

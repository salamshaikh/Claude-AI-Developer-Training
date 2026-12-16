"""Demo 5.3 - Summarise a long document using staged processing (map-reduce).

Run:  python -m demos.lesson5.d09_long_doc_staged

Current Claude models have very large context windows (1M tokens for Opus 5.5
per Anthropic's model table, Dec 2026), so this 9,000-word handbook WOULD fit
in one request. We stage it anyway because staging:
  * keeps each step focused (better recall of detail per section),
  * lets you process documents larger than any window,
  * lets you cache, retry or parallelise one chunk at a time,
  * gives you per-section summaries you can show and cite.
"""
import re

from common.claude import ask, banner, client
from common.config import DATA_DIR, MODEL

text = open(f"{DATA_DIR}/policy_handbook.txt", encoding="utf-8").read()

# 0. Measure before you send: count_tokens is free of generation cost.
count = client.messages.count_tokens(model=MODEL, messages=[{"role": "user", "content": text}])
print(f"Handbook: {len(text.split())} words, {count.input_tokens} input tokens")

# 1. Split on the document's own structure (headings), not every N characters.
chunks = [c.strip() for c in re.split(r"\n(?=## Section)", text) if c.strip().startswith("## Section")]
print(f"Split into {len(chunks)} sections")

# 2. MAP: summarise each section independently.
partials = []
for i, chunk in enumerate(chunks, 1):
    title = chunk.splitlines()[0]
    summary = ask(f"""<instructions>Extract the concrete rules (numbers, deadlines, owners) from
this handbook section as at most 4 bullets. Skip generic background text.</instructions>
<section>
{chunk}
</section>""", max_tokens=400)
    partials.append(f"<section_summary title=\"{title}\">\n{summary}\n</section_summary>")
    print(f"  mapped {i}/{len(chunks)}: {title}")

# 3. REDUCE: combine the partial summaries into one briefing.
banner("FINAL BRIEFING")
print(ask("""<instructions>Using only the section summaries, write a one-page 'what every new
employee must know' briefing: 8-12 bullets grouped under short headings, each bullet citing
its section number.</instructions>
""" + "\n".join(partials)))

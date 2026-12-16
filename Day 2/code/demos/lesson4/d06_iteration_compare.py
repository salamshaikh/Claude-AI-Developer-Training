"""Demo 4.6 - Prompt iteration and response comparison.

Run:  python -m demos.lesson4.d06_iteration_compare

Three versions of the same prompt run against the same inputs. For each we
measure simple, objective things: did the output follow the format, how long
was it, how many tokens did it cost. Iterating with measurements beats
'it feels better'.
"""
import re
import time

from common.claude import banner, create_message, text_of

TICKETS = [
    "Phishing email asked for my password and I entered it.",
    "Where do I find the remote working policy?",
    "Our GBP 60,000 software purchase needs approval, who signs?",
]

VERSIONS = {
    "v1 vague": "What kind of ticket is this? {t}",
    "v2 labels": "Classify as it, hr, finance or security and give priority low/medium/high: {t}",
    "v3 format+tags": (
        "<instructions>Classify the ticket. Categories: it, hr, finance, security. "
        "Priority: low, medium, high (high = security risk or work stopped).\n"
        "Reply with ONLY: category=<c>; priority=<p></instructions>\n<ticket>{t}</ticket>"
    ),
}
PATTERN = re.compile(r"^category=(it|hr|finance|security); priority=(low|medium|high)$")

rows = []
for name, template in VERSIONS.items():
    ok = tokens = chars = 0
    start = time.time()
    for t in TICKETS:
        r = create_message(messages=[{"role": "user", "content": template.format(t=t)}], max_tokens=300)
        out = text_of(r)
        ok += bool(PATTERN.match(out.strip()))
        tokens += r.usage.output_tokens
        chars += len(out)
    rows.append((name, ok, len(TICKETS), tokens, chars // len(TICKETS), time.time() - start))

banner("COMPARISON")
print(f"{'version':<16}{'format ok':>10}{'out tokens':>12}{'avg chars':>11}{'seconds':>9}")
for name, ok, n, tok, avg, secs in rows:
    print(f"{name:<16}{f'{ok}/{n}':>10}{tok:>12}{avg:>11}{secs:>9.1f}")

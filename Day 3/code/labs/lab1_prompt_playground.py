"""Lab 1 - Prompt Engineering Playground.

Run:   python -m labs.lab1_prompt_playground            (interactive)
       python -m labs.lab1_prompt_playground --demo     (scripted 3-variant run)

Features
  * pick a system prompt from the library or type your own
  * pick a prompt template (or 'raw' to type the whole prompt)
  * run several prompt VARIANTS against the same task
  * see the responses one after another with tokens and timing
  * every run is appended to playground_runs.md so you can document results
"""
from __future__ import annotations

import argparse
import datetime as dt
import time

from common.claude import check_stop, safe_call, text_of
from common.config import DATA_DIR, MODEL
from common.prompts import SYSTEM_PROMPTS, TEMPLATES, get_template

LOG_FILE = "playground_runs.md"
MAX_INPUT_CHARS = 20_000


def choose(prompt: str, options: list[str]) -> str:
    for i, opt in enumerate(options, 1):
        print(f"  {i}. {opt}")
    while True:
        raw = input(f"{prompt} [1-{len(options)}]: ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        print("  Please type one of the numbers.")


def read_multiline(label: str) -> str:
    print(f"{label} (finish with a line containing only END):")
    lines = []
    while (line := input()) != "END":
        lines.append(line)
    text = "\n".join(lines).strip()
    if len(text) > MAX_INPUT_CHARS:
        raise ValueError(f"Input longer than {MAX_INPUT_CHARS} characters; shorten it.")
    return text


def run_variant(name: str, system: str, prompt: str, effort: str = "low") -> dict:
    start = time.time()
    response = safe_call(system=system, messages=[{"role": "user", "content": prompt}],
                         output_config={"effort": effort})
    check_stop(response)
    return {"name": name, "system": system, "prompt": prompt, "effort": effort,
            "output": text_of(response), "in": response.usage.input_tokens,
            "out": response.usage.output_tokens, "secs": time.time() - start,
            "stop": response.stop_reason}


def show_and_log(task: str, results: list[dict]) -> None:
    print("\n" + "#" * 72)
    for r in results:
        print(f"\n=== {r['name']}  (in={r['in']} out={r['out']} {r['secs']:.1f}s, effort={r['effort']})")
        print(r["output"])
    print("\n" + "#" * 72 + "\nSummary:")
    print(f"{'variant':<28}{'in':>7}{'out':>7}{'secs':>7}{'chars':>8}")
    for r in results:
        print(f"{r['name'][:27]:<28}{r['in']:>7}{r['out']:>7}{r['secs']:>7.1f}{len(r['output']):>8}")

    with open(LOG_FILE, "a", encoding="utf-8") as fh:
        fh.write(f"\n## Run {dt.datetime.now():%Y-%m-%d %H:%M} - model {MODEL}\n\nTask: {task}\n\n")
        for r in results:
            fh.write(f"### {r['name']}\n- effort: {r['effort']} | tokens in/out: {r['in']}/{r['out']} "
                     f"| {r['secs']:.1f}s | stop: {r['stop']}\n\n**System:** {r['system']}\n\n"
                     f"**Prompt:**\n```\n{r['prompt']}\n```\n\n**Output:**\n\n{r['output']}\n\n"
                     "**My observations:** _(fill in: accuracy, format, tone, length, issues)_\n\n")
    print(f"\nLogged to {LOG_FILE}. Add your observations there.")


def interactive() -> None:
    print("Prompt Engineering Playground. Ctrl+C to quit.\n")
    task = input("Describe the task in one line (for your log): ").strip() or "untitled task"
    n = int(input("How many prompt variants to compare? [2-5]: ") or 3)
    n = max(2, min(n, 5))
    results = []
    for i in range(1, n + 1):
        print(f"\n--- Variant {i} ---\nSystem prompt:")
        sys_choice = choose("Choose", list(SYSTEM_PROMPTS) + ["custom"])
        system = input("Type the system prompt: ") if sys_choice == "custom" else SYSTEM_PROMPTS[sys_choice]
        print("Prompt template:")
        tpl_choice = choose("Choose", list(TEMPLATES) + ["raw"])
        if tpl_choice == "raw":
            prompt = read_multiline("Type the full prompt")
        else:
            tpl = get_template(tpl_choice)
            values = {k: read_multiline(f"Value for ${k}") for k in tpl.required}
            prompt = tpl.render(**values)
        effort = input("Effort (low/medium/high) [low]: ").strip() or "low"
        if effort not in ("low", "medium", "high", "xhigh", "max"):
            effort = "low"
        results.append(run_variant(f"V{i} {sys_choice}/{tpl_choice}", system, prompt, effort))
    show_and_log(task, results)


def demo() -> None:
    """Three variations of the same task, for the trainer's live demo."""
    report = open(f"{DATA_DIR}/business_report.txt", encoding="utf-8").read()
    task = "Brief the COO on the Q3 report"
    variants = [
        ("V1 basic", SYSTEM_PROMPTS["default"], f"Summarise this report:\n{report}"),
        ("V2 template", SYSTEM_PROMPTS["default"],
         get_template("summarise").render(document=report, audience="the COO", max_words=80)),
        ("V3 role+template", SYSTEM_PROMPTS["enterprise_assistant"],
         get_template("summarise").render(document=report, audience="the COO, who must decide on "
                                          "the agency-staff budget today", max_words=80)),
    ]
    show_and_log(task, [run_variant(*v) for v in variants])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", action="store_true", help="run three scripted variants")
    args = ap.parse_args()
    try:
        demo() if args.demo else interactive()
    except (KeyboardInterrupt, EOFError):
        print("\nBye.")
    except ValueError as err:
        print("Input error:", err)

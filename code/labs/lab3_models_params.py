"""Lab 3: compare models, output limits, effort levels and consistency.
Results are saved to lab3_results.csv."""
import _path  # noqa: F401
import csv
import time

import anthropic

from common import FAST_MODEL, MODEL, ROOT, get_client, text_of
from pricing import estimate_cost

PROMPT = ("A warehouse ships 1,240 orders a day with a 2.5% error rate. A scanner system "
          "costs $18,000 and cuts errors by 60%. Each error costs $12. "
          "When does it pay for itself? Show the steps briefly.")

# (experiment, model, max_tokens, extra request fields)
RUNS = [
    ("model", FAST_MODEL, 4096, {}),
    ("model", MODEL, 4096, {}),
    ("limit", MODEL, 60, {}),
    ("limit", MODEL, 1024, {}),
    ("effort", MODEL, 8192, {"output_config": {"effort": "low"}}),
    ("effort", MODEL, 8192, {"output_config": {"effort": "high"}}),
    ("consistency", FAST_MODEL, 4096, {}),
    ("consistency", FAST_MODEL, 4096, {}),
    ("consistency", FAST_MODEL, 4096, {}),
]


def main() -> None:
    client = get_client()
    rows = []
    for experiment, model, max_tokens, extra in RUNS:
        start = time.perf_counter()
        try:
            message = client.messages.create(
                model=model, max_tokens=max_tokens,
                messages=[{"role": "user", "content": PROMPT}], **extra)
        except anthropic.APIError as exc:
            print(f"{experiment} {model}: {exc.message}")
            continue
        seconds = time.perf_counter() - start
        text = text_of(message)
        row = {
            "experiment": experiment, "model": model, "max_tokens": max_tokens,
            "effort": extra.get("output_config", {}).get("effort", "default"),
            "seconds": round(seconds, 2), "stop_reason": message.stop_reason,
            "input_tokens": message.usage.input_tokens,
            "output_tokens": message.usage.output_tokens,
            "usd": f"{estimate_cost(model, message.usage):.6f}",
            "answer_start": " ".join(text.split())[:120],
        }
        rows.append(row)
        print(f"\n--- {experiment} | {model} | max_tokens={max_tokens} | effort={row['effort']}")
        print(text or "(no visible text: the token limit was used before the answer)")
        print(f"[{row['seconds']}s {row['stop_reason']} out={row['output_tokens']} ${row['usd']}]")

    if rows:
        out = ROOT / "lab3_results.csv"
        with out.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        print("\nSaved", out)


if __name__ == "__main__":
    main()

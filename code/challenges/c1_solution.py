"""Challenge 1: model solution."""
import _path  # noqa: F401
import sys
from typing import Optional

import anthropic
from pydantic import BaseModel

from common import MODEL, ROOT, get_client
from pricing import estimate_cost


class Action(BaseModel):
    owner: Optional[str]
    task: str
    due: Optional[str]


class Actions(BaseModel):
    actions: list[Action]


notes = (ROOT / "data" / "meeting_notes.txt").read_text(encoding="utf-8")
try:
    response = get_client().messages.parse(
        model=MODEL, max_tokens=4096, output_format=Actions,
        system=("Extract action items from meeting notes. Use null when an owner or "
                "due date is not stated. Never invent either."),
        messages=[{"role": "user", "content": f"<notes>\n{notes}\n</notes>"}])
except anthropic.APIError as exc:
    sys.exit(f"Request failed: {exc.message}")

if response.stop_reason != "end_turn" or response.parsed_output is None:
    sys.exit(f"Incomplete result: {response.stop_reason}")

for action in response.parsed_output.actions:
    print(f"- {action.task} | owner: {action.owner} | due: {action.due}")
print(f"\ntokens in/out: {response.usage.input_tokens}/{response.usage.output_tokens}"
      f"  cost: ${estimate_cost(MODEL, response.usage):.6f}")

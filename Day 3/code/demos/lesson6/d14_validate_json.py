"""Demo 6.2 - Validate JSON responses with Python (Pydantic).

Run:  python -m demos.lesson6.d14_validate_json

Even with schema-constrained output, validate at your application boundary:
  * the schema guarantees SHAPE, not TRUTH (a valid email can still be wrong),
  * business rules (e.g. 'due date not in the past') are not in JSON Schema,
  * data from older prompts, caches or other services may not be constrained.

Part A: the SDK helper client.messages.parse(output_format=PydanticModel)
        sends the schema and validates the reply for you.
Part B: validating any JSON string yourself and handling failures.
"""
from datetime import date
from typing import Literal, Optional

import anthropic
from pydantic import BaseModel, Field, ValidationError, field_validator

from common.claude import banner, client
from common.config import MODEL


class ActionItem(BaseModel):
    owner: str = Field(description="Person responsible, or 'unassigned'")
    action: str
    due: Optional[date] = Field(default=None, description="ISO date if stated")
    priority: Literal["low", "medium", "high"]

    @field_validator("action")
    @classmethod
    def action_not_empty(cls, v: str) -> str:
        if len(v.strip()) < 3:
            raise ValueError("action is too short to be useful")
        return v.strip()


class MeetingActions(BaseModel):
    meeting: str
    items: list[ActionItem]


NOTES = """Ops weekly, 12 Nov 2026. Priya to chase StackRoute on the WMS fix by 15 Nov (high).
Tom will draft the Brightwell service-credit options before 20 Nov. Someone should update the
driver rota proposal - no owner yet. Audit evidence must reach 80% by 25 Nov (Samuel)."""

banner("PART A - messages.parse with a Pydantic model")
try:
    response = client.messages.parse(
        model=MODEL, max_tokens=2000,
        output_config={"effort": "low"},
        messages=[{"role": "user", "content": f"Extract the action items.\n<notes>\n{NOTES}\n</notes>"}],
        output_format=MeetingActions,
    )
    result: MeetingActions = response.parsed_output
    for item in result.items:
        print(f"- [{item.priority}] {item.owner}: {item.action} (due {item.due or 'no date'})")
except anthropic.APIError as e:
    print("API error:", e)
except ValidationError as e:
    print("Reply did not validate:", e)

banner("PART B - validating JSON you received from anywhere")
samples = {
    "good": '{"meeting":"Ops","items":[{"owner":"Priya","action":"Chase vendor","due":"2026-11-15","priority":"high"}]}',
    "bad priority": '{"meeting":"Ops","items":[{"owner":"Tom","action":"Draft options","due":null,"priority":"urgent"}]}',
    "not JSON": "Sure! Here are the actions: ...",
}
for label, raw in samples.items():
    try:
        parsed = MeetingActions.model_validate_json(raw)
        print(f"{label:<13} VALID   -> {len(parsed.items)} item(s)")
    except ValidationError as e:
        first = e.errors()[0]
        print(f"{label:<13} INVALID -> {first['loc']}: {first['msg']}")
print("\nIn production: log the failure, then retry once with the error message, or fall back.")

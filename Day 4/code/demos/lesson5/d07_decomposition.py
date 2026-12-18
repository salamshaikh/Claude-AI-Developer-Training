"""Demo 5.1 - Convert a complex business task into smaller subtasks.

Run:  python -m demos.lesson5.d07_decomposition

We ask Claude to PLAN, not to do the work. The plan comes back as JSON
(constrained by a schema, see Lesson 6) so the application can execute,
assign or review each subtask. Note we ask for a short rationale per step,
a concise summary, not a dump of the model's private reasoning.
"""
import json

from common.claude import banner, create_message, text_of

TASK = """Prepare Aster Freight for the Brightwell Pharma renewal on 31 January 2027.
They complained about late deliveries in Q3, the WMS fix is due 15 November,
and the contract is worth GBP 2.1m a year."""

SCHEMA = {
    "type": "object",
    "properties": {
        "goal": {"type": "string"},
        "subtasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "step": {"type": "integer"},
                    "title": {"type": "string"},
                    "owner_role": {"type": "string"},
                    "depends_on": {"type": "array", "items": {"type": "integer"}},
                    "can_ai_help": {"type": "boolean"},
                    "rationale": {"type": "string", "description": "One sentence"},
                },
                "required": ["step", "title", "owner_role", "depends_on", "can_ai_help", "rationale"],
                "additionalProperties": False,
            },
        },
        "open_questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["goal", "subtasks", "open_questions"],
    "additionalProperties": False,
}

response = create_message(
    system="You are an operations programme manager. Break work into 4-7 concrete, "
           "independently checkable subtasks. List information you would need but do not have.",
    messages=[{"role": "user", "content": f"<task>\n{TASK}\n</task>"}],
    output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
)
plan = json.loads(text_of(response))

banner(f"GOAL: {plan['goal']}")
for s in plan["subtasks"]:
    deps = ",".join(map(str, s["depends_on"])) or "-"
    ai = "AI can help" if s["can_ai_help"] else "human"
    print(f"{s['step']}. {s['title']}  [{s['owner_role']}; after: {deps}; {ai}]\n   why: {s['rationale']}")
print("\nOpen questions:")
for q in plan["open_questions"]:
    print(" -", q)

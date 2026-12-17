"""Demo 6.1 - Generate structured JSON with Claude: three levels of reliability.

Run:  python -m demos.lesson6.d13_json_output

Level 1  'please reply in JSON' (prompt only)  -> usually JSON, NOT guaranteed
Level 2  prompt + example of the shape         -> more consistent, still not guaranteed
Level 3  output_config.format json_schema      -> the API constrains the output to the schema
"""
import json

from common.claude import banner, create_message, text_of

TEXT = """From: Maria Okafor <maria.okafor@halden-retail.example>
Subject: Late deliveries again
We've had three late deliveries this month to our Leeds store. If this continues
we'll review the contract in Q1. Can someone call me this week?"""

SCHEMA = {
    "type": "object",
    "properties": {
        "customer_name": {"type": "string"},
        "company": {"type": "string"},
        "email": {"type": "string", "format": "email"},
        "sentiment": {"type": "string", "enum": ["positive", "neutral", "negative"]},
        "churn_risk": {"type": "string", "enum": ["low", "medium", "high"]},
        "requested_action": {"type": "string"},
        "late_deliveries_count": {"type": ["integer", "null"]},
    },
    "required": ["customer_name", "company", "email", "sentiment", "churn_risk",
                 "requested_action", "late_deliveries_count"],
    "additionalProperties": False,
}


def try_parse(label, raw):
    banner(label)
    print(raw)
    try:
        json.loads(raw)
        print("-> json.loads: OK")
    except json.JSONDecodeError as e:
        print(f"-> json.loads FAILED: {e}  (common causes: ``` fences, a lead-in sentence)")


r1 = create_message(messages=[{"role": "user", "content": f"Extract the key details from this email as JSON.\n\n{TEXT}"}])
try_parse("LEVEL 1 - prompt only", text_of(r1))

r2 = create_message(messages=[{"role": "user", "content": (
    f"<email>\n{TEXT}\n</email>\nReturn ONLY a JSON object, no prose, no code fences, with keys "
    "customer_name, company, email, sentiment, churn_risk, requested_action, late_deliveries_count.")}])
try_parse("LEVEL 2 - prompt + shape", text_of(r2))

r3 = create_message(
    messages=[{"role": "user", "content": f"Extract the details from this customer email.\n<email>\n{TEXT}\n</email>"}],
    output_config={"format": {"type": "json_schema", "schema": SCHEMA}},
)
try_parse("LEVEL 3 - schema-constrained (output_config.format)", text_of(r3))
data = json.loads(text_of(r3))
print(f"\nNow it's just a Python dict: churn_risk={data['churn_risk']!r}")

"""Demo 66 - Personal data: detect, mask, minimise, and log safely.

Lesson 11, Section C. No Claude calls.
Run:  python -m demos.lesson11.d66_pii_and_secure_logging
"""
from agent.registry import ToolContext
from agent.tools import build_registry
from common.claude import banner
from security.audit import audit, read_audit
from security.redaction import find_pii, redact

text = ("Customer Laura Chen (laura.chen@brightwave.example, 0161 496 0301) paid with card "
        "4111 1111 1111 1111; NI number AB 12 34 56 C. Our key is sk-ant-api03-EXAMPLEKEY123456789.")
banner("1. Detect")
print(find_pii(text))
banner("2. Redact (for logs, analytics, or any text leaving your boundary)")
print(redact(text))
banner("3. Data minimisation by role in a tool result")
reg = build_registry()
for role in ["support_agent", "account_manager"]:
    o = reg.execute("customer_lookup", {"customer_id": "CUST-1001"}, ToolContext("demo", role))
    print(f"{role:<16}", o.content[180:330])
banner("4. Secure audit log: values are redacted before they are written")
audit("demo_event", user="demo", note=text)
print(read_audit(1)[0])

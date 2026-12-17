"""Demo 36 - Tool calling during extraction: Claude reads the invoice, CHECKS the PO in our
system with a tool, then RECORDS the invoice with a strict tool. (Day 2 tool loop, reused.)

Why tools here? Structured outputs give you JSON. Tools let Claude look things up
in YOUR systems in the middle of the task, and your code stays in control of writes.

Run:  python -m demos.lesson7.d36_extract_with_tools
"""
import json
from pathlib import Path

from common import config
from common.claude import banner
from common.documents import load_file, pdf_block
from common.tool_loop import run_tool_loop

PURCHASE_ORDERS = {"PO-88215": {"supplier": "Northgate Packaging Supplies Ltd", "approved_total": 2106.00,
                                "status": "open", "budget_holder": "Priya Nair"}}
RECORDED: list[dict] = []

TOOLS = [
    {"name": "lookup_purchase_order", "strict": True,
     "description": "Look up a purchase order in Aster Freight's ERP by its number (e.g. PO-88213). "
                    "Returns supplier, approved total and status, or found=false.",
     "input_schema": {"type": "object", "properties": {"po_number": {"type": "string"}},
                      "required": ["po_number"], "additionalProperties": False}},
    
    {"name": "record_invoice", "strict": True,
     "description": "Record an extracted invoice for accounts-payable approval. Call exactly once, AFTER "
                    "checking the PO. Set needs_review=true if anything does not match the PO.",
     "input_schema": {"type": "object", "additionalProperties": False,
                      "required": ["invoice_number", "po_number", "supplier", "total", "due_date",
                                   "needs_review", "review_reason"],
                      "properties": {"invoice_number": {"type": "string"}, "po_number": {"type": "string"},
                                     "supplier": {"type": "string"}, "total": {"type": "number"},
                                     "due_date": {"type": "string", "format": "date"},
                                     "needs_review": {"type": "boolean"},
                                     "review_reason": {"type": "string"}}}},
]


def run_tool(name: str, args: dict) -> tuple[str, bool]:
    if name == "lookup_purchase_order":
        po = PURCHASE_ORDERS.get(args["po_number"].strip().upper())
        return json.dumps({"found": bool(po), **(po or {})}), False
    if name == "record_invoice":
        RECORDED.append(args)            # in real life: write to a review queue, not straight to payment
        return json.dumps({"recorded": True, "queue": "ap-review" if args["needs_review"] else "ap-approve"}), False
    return f"Unknown tool {name}", True


messages = [{"role": "user", "content": [
    pdf_block(load_file(Path(config.SAMPLES_DIR, "invoice_INV-2026-0412.pdf")), title="incoming invoice"),
    {"type": "text", "text": "Process this invoice: find its PO number, check it with lookup_purchase_order, "
                             "compare supplier and total, then call record_invoice."}]}]
banner("Extraction with tools")
answer, history = run_tool_loop(messages, TOOLS, run_tool,
                                system="You are an accounts-payable assistant. Use the tools; never invent PO data.")
print("\nFinal answer:", answer)
print("\nRecorded by OUR code:", json.dumps(RECORDED, indent=2))

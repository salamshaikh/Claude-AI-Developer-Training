"""Demo 28 - Extract information from a business document image (hotel receipt) and check policy.

Claude reads the image; Python applies the expenses policy (POL-001: hotel cap GBP 110/night
outside London, alcohol not reimbursable). The model extracts; code decides.

Run:  python -m demos.lesson7.d28_image_business_doc
"""
from pathlib import Path

from pydantic import BaseModel

from common import config
from common.claude import banner
from common.documents import image_block, load_file
from common.extraction import extract, to_pretty_json


class ReceiptLine(BaseModel):
    date: str | None
    description: str
    amount: float
    category: str  # room | food | alcohol | other


class Receipt(BaseModel):
    merchant: str
    city: str | None
    guest_name: str | None
    company: str | None
    nights: int | None
    lines: list[ReceiptLine]
    total: float
    currency: str
    payment_method: str | None


HOTEL_CAP = {"london": 160.0}
DEFAULT_CAP = 110.0

data = load_file(Path(config.SAMPLES_DIR, "receipt_hotel.png"))
receipt, usage = extract(Receipt, [image_block(data)],
                         "Extract the receipt. category must be one of: room, food, alcohol, other. "
                         "Copy amounts exactly. Do not include masked card digits beyond what is printed.")
banner("Extracted receipt")
print(to_pretty_json(receipt))

banner("Policy check (Python, not the model)")
cap = HOTEL_CAP.get((receipt.city or "").lower(), DEFAULT_CAP)
issues = []
for line in receipt.lines:
    if line.category == "room" and line.amount > cap:
        issues.append(f"{line.description}: GBP {line.amount:.2f} exceeds the GBP {cap:.0f} cap "
                      f"by GBP {line.amount - cap:.2f}")
    if line.category == "alcohol":
        issues.append(f"{line.description}: alcohol is not reimbursable (GBP {line.amount:.2f})")
lines_total = round(sum(line.amount for line in receipt.lines), 2)
if abs(lines_total - receipt.total) > 0.02:
    issues.append(f"Lines add to {lines_total}, receipt total says {receipt.total}: check the image")
print("\n".join(f"- {i}" for i in issues) or "No policy issues found.")

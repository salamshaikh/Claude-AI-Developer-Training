"""Demo 31 - Extract a table from an image into JSON and CSV.

Run:  python -m demos.lesson7.d31_image_table
"""
import csv
import io
from pathlib import Path

from pydantic import BaseModel

from common import config
from common.claude import banner
from common.documents import image_block, load_file
from common.extraction import extract


class RateRow(BaseModel):
    zone: str
    up_to_250kg: float
    kg_251_500: float
    kg_501_1000: float
    next_day_surcharge: float


class RateCard(BaseModel):
    title: str
    currency: str
    valid_from: str | None
    valid_to: str | None
    rows: list[RateRow]


card, _ = extract(RateCard, [image_block(load_file(Path(config.SAMPLES_DIR, "rate_card_table.png")))],
                  "Transcribe the rate table exactly, one row per zone, numbers without currency symbols.")
banner(f"{card.title} ({card.currency}) - {len(card.rows)} rows")
buf = io.StringIO()
writer = csv.DictWriter(buf, fieldnames=list(RateRow.model_fields))
writer.writeheader()
for row in card.rows:
    writer.writerow(row.model_dump())
print(buf.getvalue())

out_path = Path(config.DATA_DIR, "output", "rate_card_table.csv")
out_path.parent.mkdir(parents=True, exist_ok=True)
out_path.write_text(buf.getvalue(), encoding="utf-8", newline="")
print(f"CSV saved to: {out_path}")

banner("Sanity checks")
print("5 zones expected:", "OK" if len(card.rows) == 5 else f"got {len(card.rows)}")
bad = [r.zone for r in card.rows if not (r.up_to_250kg < r.kg_251_500 < r.kg_501_1000)]
print("Prices rise with weight:", "OK" if not bad else f"check {bad}")

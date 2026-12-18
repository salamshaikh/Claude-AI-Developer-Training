"""Demo 30 - Compare information across multiple images (Q3 vs Q4 revenue charts).

Images are labelled with text blocks ("Image 1: ...") so Claude can refer to them.
We then VERIFY the model's numbers with Python - charts are easy to misread.

Run:  python -m demos.lesson7.d30_compare_images
"""
from pathlib import Path

from pydantic import BaseModel

from common import config
from common.claude import banner
from common.documents import image_block, load_file
from common.extraction import extract, to_pretty_json


class RegionChange(BaseModel):
    region: str
    q3: float
    q4: float
    change: float
    change_percent: float


class ChartComparison(BaseModel):
    unit: str
    regions: list[RegionChange]
    biggest_growth: str
    declines: list[str]
    commentary: str


content = []
for i, name in enumerate(["sales_q3.png", "sales_q4.png"], 1):
    content += [{"type": "text", "text": f"Image {i}: {name}"},
                image_block(load_file(Path(config.SAMPLES_DIR, name)))]
result, _ = extract(ChartComparison, content,
                    "Read the value labels on both bar charts and compare Q3 (image 1) with Q4 (image 2) "
                    "for every region. change = q4 - q3; change_percent rounded to 1 decimal.")
banner("Comparison")
print(to_pretty_json(result))

banner("Python verification of the model's arithmetic")
for r in result.regions:
    ok_change = abs((r.q4 - r.q3) - r.change) < 0.01
    ok_pct = r.q3 and abs((r.q4 - r.q3) / r.q3 * 100 - r.change_percent) < 0.11
    print(f"{r.region:10} change {'OK' if ok_change else 'WRONG'}  percent {'OK' if ok_pct else 'WRONG'}")

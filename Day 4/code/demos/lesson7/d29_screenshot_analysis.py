"""Demo 29 - Analyse an application screenshot and produce a structured incident triage.

Run:  python -m demos.lesson7.d29_screenshot_analysis [screenshot.png]
"""
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from common import config
from common.claude import banner
from common.documents import image_block, load_file, shrink_image
from common.extraction import extract, to_pretty_json


class ScreenshotTriage(BaseModel):
    application: str
    screen: str
    error_code: str | None
    error_message: str | None
    affected_records: list[str] = Field(description="IDs visible on screen that are affected")
    likely_cause: str
    severity: Literal["sev1", "sev2", "sev3", "sev4"]
    recommended_actions: list[str]
    visible_ui_actions: list[str] = Field(description="Buttons or links visible on screen")


path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(config.SAMPLES_DIR, "wms_error_screenshot.png"))
data, media_type = shrink_image(load_file(path))
triage, _ = extract(ScreenshotTriage, [image_block(data, media_type)],
                    "Triage this screenshot for the IT service desk. Base the likely cause only on what "
                    "is visible. Severity: sev2 if customer deliveries are at risk, else sev3/sev4.")
banner("Screenshot triage")
print(to_pretty_json(triage))

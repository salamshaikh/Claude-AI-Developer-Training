"""Demo 27 - Image understanding basics: describe an image, see the request and response structure.

Run:  python -m demos.lesson7.d27_image_basics [path/to/image.png]
"""
import json
import sys
import time
from pathlib import Path

from common import config
from common.claude import banner, check_stop, safe_call, text_of, usage_line
from common.documents import DocumentError, image_block, inspect_image, load_file, shrink_image, summarise_request

path = Path(sys.argv[1] if len(sys.argv) > 1 else Path(config.SAMPLES_DIR, "wms_error_screenshot.png"))
try:
    raw = load_file(path)
    info = inspect_image(raw)                              # real type from magic bytes, dimensions
    data, media_type = shrink_image(raw)                   # downscale if larger than the model uses
except DocumentError as err:
    sys.exit(f"Cannot use {path.name}: {err}")
print(f"{path.name}: {info.media_type} {info.width}x{info.height}px, ~{info.estimated_tokens:,} image tokens")

content = [image_block(data, media_type),                 # image FIRST
           {"type": "text", "text": "Describe this image for a colleague who cannot see it: "
                                    "what it is, the main elements, and anything that needs attention."}]
banner("Request structure")
print(json.dumps({"role": "user", "content": summarise_request(content)}, indent=2))

banner("Response")
t = time.time()
r = safe_call(messages=[{"role": "user", "content": content}])
check_stop(r)
print(text_of(r))
print(f"\n({usage_line(r, t)})")
print("Response structure: r.content is a LIST of blocks; we join the 'text' blocks with text_of().")

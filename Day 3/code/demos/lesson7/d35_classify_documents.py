"""Demo 35 - Classify every document in a folder and route it (PDFs, images and text).

Run:  python -m demos.lesson7.d35_classify_documents [folder]
"""
import sys
from pathlib import Path

from common import config
from common.claude import banner
from common.documents import DocumentError, block_for_file
from common.extraction import DocumentClassification, extract

folder = Path(sys.argv[1] if len(sys.argv) > 1 else config.SAMPLES_DIR)
banner(f"Classifying files in {folder}")
print(f"{'file':34} {'category':24} {'conf':6} {'route':26} PII")
for path in sorted(folder.iterdir()):
    if path.suffix.lower() not in {".pdf", ".png", ".jpg", ".jpeg", ".txt"}:
        continue
    try:
        block = block_for_file(path.read_bytes(), name=path.name)
    except DocumentError as err:
        print(f"{path.name:34} SKIPPED: {err}")
        continue
    if path.name == "policy_handbook.pdf":
        print(f"{path.name:34} (skipped in class to save tokens: 12 pages)")
        continue
    c, _ = extract(DocumentClassification, [block],
                   "Classify this document for the mailroom. Route to manual_review if unsure.",
                   max_tokens=600)
    print(f"{path.name:34} {c.category:24} {c.confidence:6} {c.suggested_route:26} "
          f"{'yes' if c.contains_personal_data else 'no'}")

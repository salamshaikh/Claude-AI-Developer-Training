"""Demo 26 - Files API: upload once, reference by file_id in many requests.

OPTIONAL / INFRASTRUCTURE: needs Files API access on your account (first-party Claude API;
not on Amazon Bedrock or Google Vertex AI). Uploaded files persist until deleted, so this
demo deletes its file at the end. Do not upload confidential data in class.

Run:  python -m demos.lesson7.d26_files_api
"""
from pathlib import Path

import anthropic

from common import config
from common.claude import banner, client, safe_call, text_of
from common.documents import file_document_block

path = Path(config.SAMPLES_DIR, "wms_api_guide.pdf")
banner("1. Upload")
try:
    uploaded = client.files.upload(file=path)          # SDK reads the file and sets the MIME type
except anthropic.APIStatusError as e:
    raise SystemExit(f"Files API unavailable ({e.status_code}): {e.message}")
print(f"file_id={uploaded.id}  size={uploaded.size_bytes} bytes  type={uploaded.mime_type}")

try:
    banner("2. Use it twice without re-sending the bytes")
    for q in ["What is the rate limit?", "When are v1 endpoints retired?"]:
        r = safe_call(messages=[{"role": "user", "content": [
            file_document_block(uploaded.id, title=path.name), {"type": "text", "text": q}]}])
        print(f"Q: {q}\nA: {text_of(r)}\n")
finally:
    banner("3. Clean up")
    client.files.delete(uploaded.id)
    print(f"deleted {uploaded.id}")

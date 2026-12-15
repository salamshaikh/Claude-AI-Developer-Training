"""Challenge 1: meeting-notes action extractor.
Read data/meeting_notes.txt and print each action with owner, task and due date
(use null when the notes give none). Requirements: structured output, a system
prompt, stop_reason check, API error handling, token and cost printout."""
import _path  # noqa: F401
from common import MODEL, ROOT, get_client

notes = (ROOT / "data" / "meeting_notes.txt").read_text(encoding="utf-8")
# TODO: your code here

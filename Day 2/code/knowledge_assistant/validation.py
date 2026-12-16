"""Day 2 enhancement 6: input validation at the application boundary."""
import re

MAX_QUESTION_CHARS = 2_000
_SECRET_PATTERNS = [
    re.compile(r"sk-ant-[A-Za-z0-9_\-]{10,}"),              # Anthropic-style keys
    re.compile(r"AKIA[0-9A-Z]{16}"),                         # AWS access key IDs
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"\b(?:\d[ -]?){13,19}\b"),                   # card-number-like digit runs
]


class InputRejected(ValueError):
    pass


def validate_question(text: str) -> str:
    if not isinstance(text, str) or not text.strip():
        raise InputRejected("Please type a question.")
    text = text.strip()
    if len(text) > MAX_QUESTION_CHARS:
        raise InputRejected(f"Questions are limited to {MAX_QUESTION_CHARS} characters.")
    for pat in _SECRET_PATTERNS:
        if pat.search(text):
            raise InputRejected("That looks like a secret or card number. Remove it and try again "
                                "(AI usage policy POL-003).")
    return text


def validate_path(path: str, allowed_suffixes=(".txt", ".md")) -> str:
    if ".." in path.replace("\\", "/").split("/"):
        raise InputRejected("Paths containing '..' are not allowed.")
    if not path.lower().endswith(allowed_suffixes):
        raise InputRejected(f"Only {', '.join(allowed_suffixes)} files are supported.")
    return path

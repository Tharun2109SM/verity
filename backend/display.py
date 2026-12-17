"""The same boundary protects every UI and sanitized report."""

import re
import unicodedata

MASK = "Withheld by the credential safety check."
PATTERN = re.compile(
    r"\b(?:pass\s*(?:words?|codes?|phrases?)|p\s*i\s*n(?:s|\s*number)?|pwd|one.time (?:code|password)|otp|login credentials?|secret key|personal identification number)\b",
    re.I,
)


def unsafe(value):
    normalized = unicodedata.normalize("NFKC", value)
    if re.search(
        r"(?i)\b(?:sk-(?:proj-)?[a-z0-9_-]{18,}|bearer\s+[a-z0-9_.-]{16,}|api[\s_-]*key|private[\s_-]*key)\b",
        normalized,
    ):
        return True
    return bool(PATTERN.search(re.sub(r"[\u200b-\u200f\ufeff._*-]", "", normalized)))


def sanitize(obj):
    if isinstance(obj, str):
        return MASK if unsafe(obj) else obj
    if isinstance(obj, dict):
        return {k: sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (tuple, list)):
        return [sanitize(v) for v in obj]
    return obj


def intervention(t):
    return {
        "answer": unsafe(t.get("answer", "")),
        "passages": [r["id"] for r in t.get("candidates", []) if unsafe(r["raw"])],
    }

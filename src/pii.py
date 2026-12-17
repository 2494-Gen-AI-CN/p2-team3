"""R-14: mask emails and phone numbers, and write the one-line-per-request log."""

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from src import config

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# North American and international numbers: 555-234-5678, (555) 234 5678, +1 555.234.5678,
# +44 20 7946 0958. Learner ids (L-1001) and dates (2026-12-18) do not match.
PHONE_RE = re.compile(
    r"(?<![\w-])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)|\d{2,4})[\s.-]?\d{3,4}[\s.-]?\d{4}(?![\w-])"
)


def mask_pii(text: str) -> str:
    """Replace email addresses with [EMAIL] and phone numbers with [PHONE]."""
    text = EMAIL_RE.sub("[EMAIL]", text or "")
    return PHONE_RE.sub("[PHONE]", text)


def append_jsonl(path: Path, record: dict) -> None:
    """Append one JSON line. Every string value is masked again on the way out."""
    path.parent.mkdir(parents=True, exist_ok=True)
    safe = _mask_values(record)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(safe, ensure_ascii=False) + "\n")


def log_request(record: dict) -> None:
    record = {"timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"), **record}
    append_jsonl(config.WORKFLOW_LOG, record)


def _mask_values(value):
    if isinstance(value, str):
        return mask_pii(value)
    if isinstance(value, dict):
        return {k: _mask_values(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_mask_values(v) for v in value]
    return value

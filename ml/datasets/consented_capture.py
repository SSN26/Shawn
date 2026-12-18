"""Consent-gated, PII-redacted capture pipeline for continuous AI model improvement."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


PII_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(?:\+?263|0)7[1378]\d{7}\b"), "[PHONE]"),
    (re.compile(r"\b\d{11}\b"), "[METER_NUMBER]"),
    (re.compile(r"\b(?:STU|HCC|MTR|INV|SHN|RCP)-[A-Z0-9-]+\b", re.IGNORECASE), "[REFERENCE_ID]"),
    (re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"), "[EMAIL]"),
]


def anonymize_utterance(text: str) -> str:
    """Redact phone numbers, meter IDs, emails, and account references before storage."""
    cleaned = text
    for pattern, token in PII_PATTERNS:
        cleaned = pattern.sub(token, cleaned)
    return cleaned


def capture_consented_example(
    *,
    utterance: str,
    predicted_intent: str,
    corrected_intent: str | None,
    language: str,
    confidence: float,
    user_consented: bool,
    output_file: Path | None = None,
) -> dict[str, Any] | None:
    """Record an anonymized example ONLY when explicit user AI training consent is True."""
    if not user_consented:
        return None

    target = output_file or (Path(__file__).resolve().parent / "consented" / "anonymized_examples.jsonl")
    target.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "text": anonymize_utterance(utterance),
        "predicted_intent": predicted_intent,
        "reviewed_intent": corrected_intent,
        "language": language,
        "confidence": round(float(confidence), 4),
        "source_type": "consented_anonymized",
        "is_synthetic": False,
        "is_anonymized": True,
        "captured_at": datetime.now(timezone.utc).isoformat(),
    }
    with target.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record

"""Lightweight NLP/cleanup helpers for OCR text."""
from __future__ import annotations

import re


def clean_text(text: str) -> str:
    """Normalize OCR whitespace noise."""
    if not text:
        return ""
    # unify unicode spaces / nbsp
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = "\n".join(line.strip() for line in text.splitlines())
    return text.strip()


def normalize_field_value(raw: str) -> str:
    """Strip trailing punctuation / quotes the LLM sometimes adds."""
    raw = raw.strip()
    raw = raw.strip("\"'“”‘’")
    raw = re.sub(r"\s+", " ", raw)
    return raw


def looks_like_email(value: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value or ""))

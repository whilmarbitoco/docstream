"""Pluggable AI-agent extraction layer.

Swap the concrete Extractor without touching the pipeline:
  - LLMExtractor   : real cloud LLM via litellm (GPT/Claude/Gemini/...)
  - FakeExtractor  : deterministic stub for tests / offline runs
"""
from __future__ import annotations

import abc
import json
from typing import List

from docstream.config import Config
from docstream.models import ExtractionResult, FieldResult, ExtractionSchema


class Extractor(abc.ABC):
    @abc.abstractmethod
    def extract(self, ocr_text: str, schema: ExtractionSchema) -> dict:
        """Return {field_name: {"value": ..., "confidence": 0..1}}."""
        ...


_SYSTEM_PROMPT = (
    "You are a precise data-extraction agent. Given OCR text from a document and a "
    "JSON schema of target fields, extract each field. Return ONLY valid JSON of the "
    "form {\"<field_name>\": {\"value\": <value or null>, \"confidence\": <0..1>}}. "
    "Use null when a field is absent. Set confidence low (<0.5) when unsure or OCR is garbled."
)


def _user_prompt(ocr_text: str, schema: ExtractionSchema) -> str:
    return (
        f"TARGET SCHEMA:\n{schema.model_dump_json(indent=2)}\n\n"
        f"OCR TEXT:\n\"\"\"\n{ocr_text}\n\"\"\""
    )


class LLMExtractor(Extractor):
    def __init__(self, config: Config):
        try:
            import litellm
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("litellm not installed. pip install litellm") from e
        if not config.llm_api_key:
            raise RuntimeError(
                "No LLM API key found. Set LLM_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY."
            )
        self.litellm = litellm
        self.model = config.llm_provider_model
        self.api_key = config.llm_api_key

    def extract(self, ocr_text: str, schema: ExtractionSchema) -> dict:
        resp = self.litellm.completion(
            model=self.model,
            api_key=self.api_key,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": _user_prompt(ocr_text, schema)},
            ],
            response_format={"type": "json_object"},
            temperature=0,
        )
        content = resp.choices[0].message.content
        return json.loads(content)


class FakeExtractor(Extractor):
    """Deterministic offline extractor for tests/demos. Label-aware stub."""
    import re as _re

    def extract(self, ocr_text: str, schema: ExtractionSchema) -> dict:
        out: dict = {}
        lowered = ocr_text.lower()
        for f in schema.fields:
            label = f.name.replace("_", " ")
            last = f.name.split("_")[-1]
            found = None
            for cand in (label, last):
                m = self._re.search(rf"{self._re.escape(cand)}\s*[:\-]\s*(.+)", lowered)
                if m:
                    found = m.group(1).splitlines()[0].strip()
                    break
            conf = 0.9 if found is not None else 0.1
            if f.type.value == "email" and not found:
                m = self._re.search(r"[\w.\-]+@[\w.\-]+\.\w+", ocr_text)
                found = m.group(0) if m else None
                conf = 0.9 if found else 0.1
            if f.type.value == "boolean" and found is None and "recommend" in lowered:
                m = self._re.search(r"recommend.*?\b(yes|no|true|false)\b", lowered)
                if m:
                    found = m.group(1)
                    conf = 0.9
            out[f.name] = {"value": found, "confidence": conf}
        return out

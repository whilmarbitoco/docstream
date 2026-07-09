"""Data models for the docstream pipeline."""
from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class FieldType(str, Enum):
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    DATE = "date"
    EMAIL = "email"


class FieldSpec(BaseModel):
    """A single target column in the output CSV."""
    name: str
    type: FieldType = FieldType.STRING
    required: bool = False
    description: str = ""
    # optional value set for categorical/choice fields
    choices: list[str] | None = None
    # regex the extracted value must satisfy (after type coercion)
    pattern: str | None = None


class ExtractionSchema(BaseModel):
    """Defines what the AI agent must extract and how to validate it."""
    name: str
    description: str = ""
    fields: list[FieldSpec]

    @classmethod
    def from_file(cls, path: str) -> "ExtractionSchema":
        import json
        with open(path, "r", encoding="utf-8") as fh:
            return cls.model_validate(json.load(fh))


class FieldResult(BaseModel):
    name: str
    value: Any = None
    raw: Any = None           # what the agent returned before validation
    confidence: float = 0.0   # 0..1 from the agent
    valid: bool = True
    error: str | None = None


class ExtractionResult(BaseModel):
    source: str
    fields: list[FieldResult]
    needs_review: bool = False

    def to_row(self) -> dict[str, Any]:
        return {fr.name: fr.value for fr in self.fields}

    def review_flags(self) -> list[str]:
        return [fr.name for fr in self.fields if not fr.valid or fr.confidence < 0.5]

"""Pipeline orchestration: file -> OCR -> NLP -> agent extract -> validate -> CSV."""
from __future__ import annotations

import os
import re
from typing import List

from docstream.config import Config
from docstream.extractor import Extractor
from docstream.models import (
    ExtractionResult,
    ExtractionSchema,
    FieldResult,
    FieldSpec,
    FieldType,
)
from docstream.nlp import clean_text, looks_like_email, normalize_field_value
from docstream.ocr import OCRAdapter, get_ocr_adapter


def _pdf_to_images(path: str, dpi: int = 200) -> List:
    import fitz  # PyMuPDF
    from PIL import Image
    imgs = []
    doc = fitz.open(path)
    for page in doc:
        pix = page.get_pixmap(dpi=dpi)
        imgs.append(Image.frombytes("RGB", [pix.width, pix.height], pix.samples))
    return imgs


def _load_source_images(path: str) -> List:
    from PIL import Image
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return _pdf_to_images(path)
    if ext in (".png", ".jpg", ".jpeg", ".bmp", ".tiff", ".webp"):
        return [Image.open(path)]
    raise ValueError(f"Unsupported source type: {ext}")


def _coerce(value, ftype: FieldType):
    """Coerce a raw string/value into the field's typed value. Raises ValueError on failure."""
    if value is None:
        return None
    if isinstance(value, str):
        value = normalize_field_value(value)
    if ftype == FieldType.STRING:
        return str(value)
    if ftype == FieldType.INTEGER:
        return int(str(value).strip())
    if ftype == FieldType.FLOAT:
        return float(str(value).strip())
    if ftype == FieldType.BOOLEAN:
        s = str(value).strip().lower()
        if s in ("true", "yes", "y", "1", "recommend", "would recommend"):
            return True
        if s in ("false", "no", "n", "0"):
            return False
        raise ValueError(f"not a boolean: {value!r}")
    if ftype == FieldType.EMAIL:
        if not looks_like_email(str(value)):
            raise ValueError(f"not an email: {value!r}")
        return str(value)
    if ftype == FieldType.DATE:
        # accept ISO; leave further parsing to downstream
        return str(value)
    return value


def _validate(fr: FieldResult, spec: FieldSpec) -> None:
    if fr.value is None:
        fr.valid = not spec.required
        if spec.required:
            fr.error = "required field missing"
        return
    if spec.choices is not None:
        allowed = {str(c).lower() for c in spec.choices}
        if str(fr.value).lower() not in allowed:
            fr.valid = False
            fr.error = f"value {fr.value!r} not in allowed choices"
    if spec.pattern is not None and not re.search(spec.pattern, str(fr.value)):
        fr.valid = False
        fr.error = f"value {fr.value!r} fails pattern {spec.pattern}"


def run_pipeline(
    source_path: str,
    schema: ExtractionSchema,
    extractor: Extractor,
    config: Config | None = None,
    ocr_adapter: OCRAdapter | None = None,
) -> ExtractionResult:
    config = config or Config.load()
    ocr_adapter = ocr_adapter or get_ocr_adapter(config)

    images = _load_source_images(source_path)
    ocr_result = ocr_adapter.ocr_images(images)
    clean = clean_text(ocr_result.text)

    raw = extractor.extract(clean, schema)

    field_results: List[FieldResult] = []
    for spec in schema.fields:
        entry = raw.get(spec.name, {}) or {}
        raw_value = entry.get("value")
        confidence = float(entry.get("confidence", 0.0))
        fr = FieldResult(name=spec.name, raw=raw_value, confidence=confidence)
        try:
            fr.value = _coerce(raw_value, spec.type)
            _validate(fr, spec)
        except (ValueError, TypeError) as e:
            fr.value = raw_value
            fr.valid = False
            fr.error = str(e)
        field_results.append(fr)

    needs_review = any((not fr.valid) or fr.confidence < 0.5 for fr in field_results)
    return ExtractionResult(source=os.path.basename(source_path), fields=field_results, needs_review=needs_review)

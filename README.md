# docstream

Schema-driven document-intake pipeline: **OCR → NLP/cleanup → pluggable AI agent → validate → CSV → import**.

Encode a stack of hardcopy surveys/forms/invoices in minutes instead of a full day of manual typing. You define the *target columns* once (a JSON schema); the pipeline fills them from any scanned document and flags low-confidence fields for review.

## Pipeline

```
[PDF / image]
   │
   ▼
① INGEST       normalize → images (PDF→PNG via PyMuPDF)
   │
   ▼
② OCR          extract text + layout           (Tesseract default / EasyOCR fallback / pluggable)
   │
   ▼
③ NLP/cleanup  whitespace normalization, email detection
   │
   ▼
④ AI AGENT     read OCR text + schema, fill fields   (litellm: GPT/Claude/Gemini/…)
   │            → {field: {value, confidence}}
   ▼
⑤ VALIDATE     coerce types, required/choices/pattern checks → per-field valid flag
   │
   ▼
⑥ CSV→IMPORT   emit CSV + persist job to SQLite (review flags highlighted)
```

## Install

```bash
uv pip install --python /opt/data/.venv/bin/python -e .
# OCR engine: set OCR_ENGINE=tesseract (needs system tesseract binary)
#   or OCR_ENGINE=easyocr (pip-installable, no system binary)
# LLM: export OPENAI_API_KEY=...  (or ANTHROPIC_API_KEY / GEMINI_API_KEY)
#       LLM_PROVIDER_MODEL=openai/gpt-4o
cp .env.example .env   # edit keys/model
```

## Quick start (offline demo — no keys, no OCR binary)

```bash
python -m docstream.cli scan.png docstream/schemas/survey_example.json \
  --fake --fake-ocr "$(printf 'Name: Maria Santos\nEmail: maria.santos@example.com\nAge: 34\nSatisfaction: 5\nWould you recommend us? Yes\nComments: Great service.')" \
  --out out.csv
```

## Real run (Tesseract + cloud LLM)

```bash
python -m docstream.cli survey_scan.png docstream/schemas/survey_example.json --out survey.csv
```

## Define your own schema

`docstream/schemas/survey_example.json`:

```json
{
  "name": "customer_survey",
  "description": "Customer feedback survey.",
  "fields": [
    {"name": "respondent_name", "type": "string", "required": true},
    {"name": "email", "type": "email", "required": false},
    {"name": "satisfaction", "type": "integer", "required": true, "choices": ["1","2","3","4","5"]}
  ]
}
```

Field types: `string | integer | float | boolean | date | email`. Add `choices` (categorical) or `pattern` (regex) to constrain.

## Pluggable layers (swap without touching the pipeline)

| Layer | Interface | Implementations |
|-------|-----------|-----------------|
| OCR   | `OCRAdapter` (`ocr_image`/`ocr_images`) | `TesseractOCR`, `EasyOCRAdapter`, `StaticOCR` (demo) |
| Agent | `Extractor` (`extract`) | `LLMExtractor` (litellm), `FakeExtractor` (offline) |
| Store | `db.save_job` | SQLite (swap for Postgres later) |

## Tests

```bash
python -m pytest tests/ -q
```

## Roadmap (P1/P2)

- **P1** batch folder → job queue + progress + aggregate CSV; real Tesseract/EasyOCR.
- **P2** review UI (Next.js) for `needs_review` rows; import adapters (Postgres / Google Sheets).

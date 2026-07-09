"""docstream CLI - run a single document through the extraction pipeline."""
from __future__ import annotations

import argparse
import json
import os
import sys

from docstream.config import Config
from docstream.extractor import FakeExtractor, LLMExtractor
from docstream.models import ExtractionResult, ExtractionSchema
from docstream.db import save_job
from docstream.ocr import StaticOCR
from docstream.pipeline import run_pipeline


def _build_extractor(config: Config, force_fake: bool):
    if force_fake:
        return FakeExtractor()
    try:
        return LLMExtractor(config)
    except RuntimeError as e:
        print(f"[warn] LLM extractor unavailable: {e}", file=sys.stderr)
        print("[warn] falling back to FakeExtractor (offline stub).", file=sys.stderr)
        return FakeExtractor()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="docstream", description="OCR+AI document -> CSV pipeline")
    p.add_argument("source", help="Path to PDF/image to process")
    p.add_argument("schema", help="Path to extraction schema JSON")
    p.add_argument("--out", help="Output CSV path (default: <workdir>/<source>.csv)")
    p.add_argument("--fake", action="store_true", help="Force offline FakeExtractor (no LLM key needed)")
    p.add_argument("--fake-ocr", metavar="TEXT", default=None,
                   help="Use a static offline OCR returning TEXT (no OCR binary needed)")
    p.add_argument("--no-save", action="store_true", help="Do not persist to job DB")
    args = p.parse_args(argv)

    config = Config.load()
    schema = ExtractionSchema.from_file(args.schema)
    extractor = _build_extractor(config, args.fake)

    ocr_adapter = None
    if args.fake_ocr is not None:
        ocr_adapter = StaticOCR(text=args.fake_ocr)

    result: ExtractionResult = run_pipeline(
        args.source, schema, extractor, config=config, ocr_adapter=ocr_adapter
    )

    import pandas as pd
    df = pd.DataFrame([result.to_row()])
    out = args.out or os.path.join(config.workdir, f"{os.path.splitext(os.path.basename(args.source))[0]}.csv")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    df.to_csv(out, index=False)

    if not args.no_save:
        save_job(config.workdir, result.source, schema.name, result.needs_review, result.model_dump_json())

    print(json.dumps(result.model_dump(), indent=2))
    print(f"\nCSV -> {out}")
    if result.needs_review:
        print(f"[review] flagged fields: {result.review_flags()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

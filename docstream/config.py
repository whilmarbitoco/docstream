"""Runtime configuration loaded from environment / .env."""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class Config:
    llm_provider_model: str = "openai/gpt-4o"
    llm_api_key: str | None = None
    ocr_engine: str = "tesseract"
    ocr_lang: str = "eng"
    workdir: str = "./runs"

    @classmethod
    def load(cls) -> "Config":
        from dotenv import load_dotenv
        load_dotenv()
        return cls(
            llm_provider_model=os.getenv("LLM_PROVIDER_MODEL", "openai/gpt-4o"),
            llm_api_key=(
                os.getenv("LLM_API_KEY")
                or os.getenv("OPENAI_API_KEY")
                or os.getenv("ANTHROPIC_API_KEY")
                or os.getenv("GEMINI_API_KEY")
            ),
            ocr_engine=os.getenv("OCR_ENGINE", "tesseract").lower(),
            ocr_lang=os.getenv("OCR_LANG", "eng"),
            workdir=os.getenv("DOCSTREAM_WORKDIR", "./runs"),
        )

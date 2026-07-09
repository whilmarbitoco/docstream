"""OCR adapters. Pluggable engine interface + Tesseract (default) and EasyOCR."""
from __future__ import annotations

import abc
from typing import List

from docstream.config import Config

# Image has no 'from_array' we need; use PIL.Image
from PIL import Image


class OCRResult:
    def __init__(self, text: str, blocks: List[dict] | None = None):
        self.text = text
        self.blocks = blocks or []  # layout/coords, when available


class OCRAdapter(abc.ABC):
    name: str = "base"

    @abc.abstractmethod
    def ocr_image(self, image: Image.Image) -> OCRResult:
        ...

    def ocr_images(self, images: List[Image.Image]) -> OCRResult:
        """Concatenate page OCR results into one document result."""
        parts: List[str] = []
        all_blocks: List[dict] = []
        for img in images:
            r = self.ocr_image(img)
            parts.append(r.text)
            all_blocks.extend(r.blocks)
        return OCRResult(text="\n\n".join(p for p in parts if p.strip()), blocks=all_blocks)


class TesseractOCR(OCRAdapter):
    name = "tesseract"

    def __init__(self, lang: str = "eng"):
        import pytesseract
        self.pytesseract = pytesseract
        self.lang = lang

    def ocr_image(self, image: Image.Image) -> OCRResult:
        text = self.pytesseract.image_to_string(image, lang=self.lang) or ""
        data = self.pytesseract.image_to_data(
            image, lang=self.lang, output_type=self.pytesseract.Output.DICT
        )
        blocks = [
            {"text": (data["text"][i] or "").strip(),
             "conf": float(data["conf"][i]),
             "left": data["left"][i], "top": data["top"][i],
             "width": data["width"][i], "height": data["height"][i]}
            for i in range(len(data["text"]))
            if (data["text"][i] or "").strip()
        ]
        return OCRResult(text=text.strip(), blocks=blocks)


class EasyOCRAdapter(OCRAdapter):
    name = "easyocr"

    def __init__(self, lang: str = "en"):
        import easyocr
        # map "eng" -> ["en"]
        self.reader = easyocr.Reader([lang.split("+")[0]])

    def ocr_image(self, image: Image.Image) -> OCRResult:
        import numpy as np
        arr = np.array(image.convert("RGB"))
        raw = self.reader.readtext(arr, detail=1)
        texts: List[str] = []
        blocks: List[dict] = []
        for bbox, txt, conf in raw:
            texts.append(txt)
            xs = [p[0] for p in bbox]
            ys = [p[1] for p in bbox]
            blocks.append({"text": txt, "conf": float(conf),
                           "left": int(min(xs)), "top": int(min(ys)),
                           "width": int(max(xs) - min(xs)), "height": int(max(ys) - min(ys))})
        return OCRResult(text="\n".join(texts), blocks=blocks)


_REGISTRY = {"tesseract": TesseractOCR, "easyocr": EasyOCRAdapter}


class StaticOCR(OCRAdapter):
    """Demo/offline adapter: returns a fixed text blob instead of running an OCR engine."""
    name = "static"

    def __init__(self, text: str = ""):
        self._text = text

    def ocr_image(self, image: Image.Image) -> OCRResult:  # pragma: no cover - uses ocr_images
        raise NotImplementedError

    def ocr_images(self, images: List[Image.Image]) -> OCRResult:
        return OCRResult(text=self._text, blocks=[])


def get_ocr_adapter(config: Config) -> OCRAdapter:
    cls = _REGISTRY.get(config.ocr_engine)
    if cls is None:
        raise ValueError(f"Unknown OCR engine: {config.ocr_engine}. Known: {list(_REGISTRY)}")
    try:
        return cls(lang=config.ocr_lang)
    except Exception as e:  # pragma: no cover - environment-specific
        raise RuntimeError(
            f"Failed to init OCR engine '{config.ocr_engine}': {e}. "
            f"If tesseract is unavailable, set OCR_ENGINE=easyocr."
        ) from e

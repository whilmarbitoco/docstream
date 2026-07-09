"""End-to-end test using the offline FakeExtractor + a fake OCR adapter (no keys, no binaries)."""
import os
import sys

import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from docstream.extractor import FakeExtractor  # noqa: E402
from docstream.models import ExtractionSchema, FieldType, FieldSpec  # noqa: E402
from docstream.ocr import OCRAdapter, OCRResult  # noqa: E402
from docstream.pipeline import run_pipeline  # noqa: E402


class FakeOCR(OCRAdapter):
    name = "fake"

    def ocr_image(self, image):  # pragma: no cover - fakes use ocr_images
        raise NotImplementedError

    def ocr_images(self, images):
        # collapse any PIL images into a known text blob
        return OCRResult(text=SAMPLE_OCR, blocks=[])


SAMPLE_OCR = (
    "Customer Feedback Survey\n"
    "Name: Maria Santos\n"
    "Email: maria.santos@example.com\n"
    "Age: 34\n"
    "Satisfaction: 5\n"
    "Would you recommend us? Yes\n"
    "Comments: Great service, very fast."
)


SCHEMA = ExtractionSchema(
    name="customer_survey",
    fields=[
        FieldSpec(name="respondent_name", type=FieldType.STRING, required=True),
        FieldSpec(name="email", type=FieldType.EMAIL, required=False),
        FieldSpec(name="age", type=FieldType.INTEGER, required=False),
        FieldSpec(name="satisfaction", type=FieldType.INTEGER, required=True,
                  choices=["1", "2", "3", "4", "5"]),
        FieldSpec(name="would_recommend", type=FieldType.BOOLEAN, required=False),
        FieldSpec(name="comments", type=FieldType.STRING, required=False),
    ],
)


def test_fake_ocr_adapter_works(tmp_path):
    img = tmp_path / "sample.png"
    Image.new("RGB", (10, 10), "white").save(img)
    res = run_pipeline(str(img), SCHEMA, FakeExtractor(), ocr_adapter=FakeOCR())
    row = res.to_row()
    assert row["email"] == "maria.santos@example.com"
    assert row["age"] == 34
    assert row["satisfaction"] == 5
    assert row["would_recommend"] is True
    assert res.needs_review is False


def test_missing_required_flags_review(tmp_path):
    img = tmp_path / "sample.png"
    Image.new("RGB", (10, 10), "white").save(img)
    # required field absent from the OCR text -> should flag for review
    bad_schema = ExtractionSchema(
        name="x",
        fields=[FieldSpec(name="invoice_number", type=FieldType.STRING, required=True)],
    )
    res = run_pipeline(str(img), bad_schema, FakeExtractor(), ocr_adapter=FakeOCR())
    inv = next(fr for fr in res.fields if fr.name == "invoice_number")
    assert inv.value is None and inv.valid is False
    assert res.needs_review is True


def test_invalid_email_flagged(tmp_path):
    img = tmp_path / "sample.png"
    Image.new("RGB", (10, 10), "white").save(img)
    class BadOCR(OCRAdapter):
        name = "bad"

        def ocr_image(self, image):  # pragma: no cover
            raise NotImplementedError

        def ocr_images(self, images):
            return OCRResult(text="Email: not-an-email\nSatisfaction: 3", blocks=[])

    res = run_pipeline(str(img), SCHEMA, FakeExtractor(), ocr_adapter=BadOCR())
    email_fr = next(f for f in res.fields if f.name == "email")
    assert email_fr.valid is False
    assert res.needs_review is True

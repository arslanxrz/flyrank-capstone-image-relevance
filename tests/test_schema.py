import pytest
from pydantic import ValidationError

from app.schemas import ImageAnalysis

GOOD = {"subject": "red fox", "subject_key": "red fox", "category": "animal",
        "attributes": ["snow"], "caption": "A fox on snow.", "confidence": 0.9}


def test_valid_output_is_accepted():
    assert ImageAnalysis(**GOOD).subject_key == "red fox"


def test_confidence_above_one_is_rejected():
    with pytest.raises(ValidationError):
        ImageAnalysis(**{**GOOD, "confidence": 94})


def test_unknown_species_is_rejected():
    with pytest.raises(ValidationError):
        ImageAnalysis(**{**GOOD, "subject_key": "unicorn"})


def test_empty_attributes_are_rejected():
    with pytest.raises(ValidationError):
        ImageAnalysis(**{**GOOD, "attributes": []})


def test_missing_field_is_rejected():
    bad = {k: v for k, v in GOOD.items() if k != "caption"}
    with pytest.raises(ValidationError):
        ImageAnalysis(**bad)


def test_text_is_cleaned():
    cleaned = ImageAnalysis(**{**GOOD, "subject": "  Red Fox ", "subject_key": "RED FOX"})
    assert cleaned.subject == "red fox" and cleaned.subject_key == "red fox"
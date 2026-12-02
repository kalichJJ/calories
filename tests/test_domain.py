from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.main import EntryInput, nutrition_payload


def test_entry_requires_exactly_one_source() -> None:
    with pytest.raises(ValidationError):
        EntryInput(quantity_grams=Decimal("100"))
    with pytest.raises(ValidationError):
        EntryInput(food_id="0f7137e6-852d-42da-9d3e-979c976b7ae8",
                   recipe_id="d7d71fd9-2754-4c70-8b84-e5591fae6e9a", quantity_grams=100)


def test_nutrition_rounding() -> None:
    assert nutrition_payload({"calories": Decimal("10.555")}) == {"calories": Decimal("10.56")}

"""Pure nutrition calculations for catalog recipes."""

from decimal import Decimal
from typing import TypeAlias

Nutrition: TypeAlias = dict[str, Decimal]
NUTRIENT_KEYS = ("calories", "proteins", "fats", "carbs")


def empty_nutrition() -> Nutrition:
    return {key: Decimal(0) for key in NUTRIENT_KEYS}


def add_food_nutrition(total: Nutrition, per_100g: Nutrition, grams: Decimal) -> None:
    """Accumulate a food's nutrients for its ingredient weight."""
    for key in NUTRIENT_KEYS:
        total[key] += per_100g[key] * grams / Decimal(100)


def nutrition_per_100g(total: Nutrition, total_weight: Decimal) -> Nutrition:
    return {
        f"{key}_per_100g": (value / total_weight * Decimal(100)).quantize(Decimal("0.01"))
        for key, value in total.items()
    }


def nutrition_for_weight(per_100g: Nutrition, grams: Decimal) -> Nutrition:
    return {key: value * grams / Decimal(100) for key, value in per_100g.items()}


def rounded_nutrition(values: Nutrition) -> Nutrition:
    return {key: value.quantize(Decimal("0.01")) for key, value in values.items()}

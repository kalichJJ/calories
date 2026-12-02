from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class IngredientInput(BaseModel):
    food_id: UUID
    quantity_grams: Decimal = Field(gt=0)


class RecipeInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    image_url: str | None = None
    icon: str | None = None
    color: str | None = None
    total_weight: Decimal = Field(gt=0)
    ingredients: list[IngredientInput] = Field(min_length=1)

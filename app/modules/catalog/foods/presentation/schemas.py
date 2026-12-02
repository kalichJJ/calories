from decimal import Decimal

from pydantic import BaseModel, Field


class FoodInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    image_url: str | None = None
    icon: str | None = None
    color: str | None = None
    calories_per_100g: Decimal = Field(ge=0)
    proteins_per_100g: Decimal = Field(ge=0)
    fats_per_100g: Decimal = Field(ge=0)
    carbs_per_100g: Decimal = Field(ge=0)


class FoodPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    image_url: str | None = None
    icon: str | None = None
    color: str | None = None
    calories_per_100g: Decimal | None = Field(default=None, ge=0)
    proteins_per_100g: Decimal | None = Field(default=None, ge=0)
    fats_per_100g: Decimal | None = Field(default=None, ge=0)
    carbs_per_100g: Decimal | None = Field(default=None, ge=0)

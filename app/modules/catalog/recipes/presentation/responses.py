from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.catalog.foods.presentation.responses import FoodResponse
from app.modules.diary.days.presentation.schemas import NutritionResponse


class IngredientResponse(BaseModel):
    food: FoodResponse
    quantity_grams: Decimal


class RecipeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    user_id: UUID
    name: str
    description: str | None = None
    image_url: str | None = None
    icon: str | None = None
    color: str | None = None
    total_weight: Decimal
    created_at: datetime
    updated_at: datetime
    ingredients: list[IngredientResponse] = Field(default_factory=list)
    nutrition: NutritionResponse
    nutrition_per_100g: dict[str, Decimal]


class RecipePage(BaseModel):
    items: list[RecipeResponse]
    offset: int
    limit: int

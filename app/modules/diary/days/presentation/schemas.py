from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field


class NutritionResponse(BaseModel):
    calories: Decimal = Decimal(0)
    proteins: Decimal = Decimal(0)
    fats: Decimal = Decimal(0)
    carbs: Decimal = Decimal(0)


class DiaryEntryResponse(BaseModel):
    id: UUID
    food_id: UUID | None = None
    recipe_id: UUID | None = None
    name: str
    quantity_grams: Decimal
    nutrition: NutritionResponse


class MealResponse(BaseModel):
    id: UUID
    name: str
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    sort_order: int
    entries: list[DiaryEntryResponse] = Field(default_factory=list)
    nutrition: NutritionResponse = Field(default_factory=NutritionResponse)


class DiaryDayResponse(BaseModel):
    id: UUID
    date: date
    meals: list[MealResponse] = Field(default_factory=list)
    nutrition: NutritionResponse
    goals: dict[str, Decimal | None]
    remaining: dict[str, Decimal | None]


class MealEntityResponse(BaseModel):
    id: UUID
    diary_day_id: UUID
    name: str
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    sort_order: int
    created_at: datetime
    updated_at: datetime

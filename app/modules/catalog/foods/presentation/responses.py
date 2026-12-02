from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel


class FoodResponse(BaseModel):
    model_config = {"from_attributes": True}
    id: UUID
    user_id: UUID
    name: str
    description: str | None = None
    image_url: str | None = None
    icon: str | None = None
    color: str | None = None
    calories_per_100g: Decimal
    proteins_per_100g: Decimal
    fats_per_100g: Decimal
    carbs_per_100g: Decimal
    created_at: datetime
    updated_at: datetime

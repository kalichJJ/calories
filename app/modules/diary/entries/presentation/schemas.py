from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class EntryInput(BaseModel):
    food_id: UUID | None = None
    recipe_id: UUID | None = None
    quantity_grams: Decimal = Field(gt=0)

    @model_validator(mode="after")
    def exactly_one(self):
        if (self.food_id is None) == (self.recipe_id is None):
            raise ValueError("Exactly one of food_id or recipe_id must be provided")
        return self

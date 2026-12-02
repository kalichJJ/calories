from pydantic import BaseModel, Field


class MealInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    sort_order: int = 0

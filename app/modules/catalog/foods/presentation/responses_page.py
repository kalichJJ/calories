from pydantic import BaseModel

from app.modules.catalog.foods.presentation.responses import FoodResponse


class FoodPage(BaseModel):
    items: list[FoodResponse]
    offset: int
    limit: int

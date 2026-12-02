from fastapi import APIRouter
from app.core.config import settings
from app.modules.diary.meals.application.use_cases import create_meal, list_meals, patch_meal, order_meal, delete_meal
from app.modules.diary.days.presentation.schemas import MealEntityResponse, MealResponse

router = APIRouter(prefix=f"{settings.api_prefix}", tags=["meals"])

router.add_api_route("/diary-days/{day_id}/meals", create_meal, methods=["POST"], response_model=MealEntityResponse, status_code=201)
router.add_api_route("/diary-days/{day_id}/meals", list_meals, methods=["GET"], response_model=list[MealResponse])
router.add_api_route("/meals/{meal_id}", patch_meal, methods=["PATCH"], response_model=MealEntityResponse)
router.add_api_route("/meals/{meal_id}/order", order_meal, methods=["PATCH"])
router.add_api_route("/meals/{meal_id}", delete_meal, methods=["DELETE"], status_code=204)



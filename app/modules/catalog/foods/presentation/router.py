from fastapi import APIRouter
from app.core.config import settings
from app.modules.catalog.foods.application.use_cases import list_foods, create_food, get_food, update_food, delete_food
from app.modules.catalog.foods.presentation.responses import FoodResponse
from app.modules.catalog.foods.presentation.responses_page import FoodPage

router = APIRouter(prefix=f"{settings.api_prefix}/foods", tags=["foods"])

router.add_api_route("", list_foods, methods=["GET"], response_model=FoodPage)
router.add_api_route("", create_food, methods=["POST"], response_model=FoodResponse, status_code=201)
router.add_api_route("/{food_id}", get_food, methods=["GET"], response_model=FoodResponse)
router.add_api_route("/{food_id}", update_food, methods=["PATCH"], response_model=FoodResponse)
router.add_api_route("/{food_id}", delete_food, methods=["DELETE"], status_code=204)



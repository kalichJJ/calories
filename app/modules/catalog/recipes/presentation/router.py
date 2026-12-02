from fastapi import APIRouter
from app.core.config import settings
from app.modules.catalog.recipes.application.use_cases import list_recipes, create_recipe, get_recipe, update_recipe, delete_recipe
from app.modules.catalog.recipes.presentation.responses import RecipeResponse, RecipePage

router = APIRouter(prefix=f"{settings.api_prefix}/recipes", tags=["recipes"])

router.add_api_route("", list_recipes, methods=["GET"], response_model=RecipePage)
router.add_api_route("", create_recipe, methods=["POST"], response_model=RecipeResponse, status_code=201)
router.add_api_route("/{recipe_id}", get_recipe, methods=["GET"], response_model=RecipeResponse)
router.add_api_route("/{recipe_id}", update_recipe, methods=["PATCH"], response_model=RecipeResponse)
router.add_api_route("/{recipe_id}", delete_recipe, methods=["DELETE"], status_code=204)



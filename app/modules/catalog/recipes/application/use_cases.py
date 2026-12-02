from app.http_context import *

from fastapi import APIRouter
from app.core.config import settings
from app.http_context import *

router = APIRouter(prefix=f"{settings.api_prefix}/recipes", tags=["recipes"])

async def list_recipes(offset: int = 0, limit: int = 50, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    recipes = (await session.scalars(select(Recipe).where(Recipe.user_id == user.id, Recipe.deleted_at.is_(None)).offset(offset).limit(min(limit, 100)))).all()
    return {"items": [{**{c.name: getattr(r, c.name) for c in Recipe.__table__.columns}, **await recipe_nutrition(session, r)} for r in recipes], "offset": offset, "limit": min(limit, 100)}



async def create_recipe(payload: RecipeInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    recipe = Recipe(user_id=user.id, **payload.model_dump(exclude={"ingredients"}))
    session.add(recipe); await session.flush()
    for ing in payload.ingredients:
        food = await session.scalar(select(Food).where(Food.id == ing.food_id, Food.user_id == user.id, Food.deleted_at.is_(None)))
        if food is None: raise HTTPException(404, "Ingredient food was not found")
        session.add(RecipeIngredient(recipe_id=recipe.id, food_id=food.id, quantity_grams=ing.quantity_grams))
    await session.commit(); await session.refresh(recipe)
    return {**{c.name: getattr(recipe, c.name) for c in Recipe.__table__.columns}, **await recipe_nutrition(session, recipe)}



async def get_recipe(recipe_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    recipe = await RecipeRepository(session).owned(recipe_id, user.id)
    if not recipe: raise HTTPException(404, "Recipe was not found")
    ingredients = (await session.execute(select(RecipeIngredient, Food).join(Food).where(RecipeIngredient.recipe_id == recipe.id))).all()
    return {**{c.name: getattr(recipe, c.name) for c in Recipe.__table__.columns}, "ingredients": [{"food": food, "quantity_grams": ing.quantity_grams} for ing, food in ingredients], **await recipe_nutrition(session, recipe)}



async def update_recipe(recipe_id: UUID, payload: RecipeInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    recipe = await RecipeRepository(session).owned(recipe_id, user.id)
    if not recipe: raise HTTPException(404, "Recipe was not found")
    foods = (await session.scalars(select(Food).where(Food.id.in_([i.food_id for i in payload.ingredients]), Food.user_id == user.id, Food.deleted_at.is_(None)))).all()
    if len(foods) != len({i.food_id for i in payload.ingredients}): raise HTTPException(404, "Ingredient food was not found")
    for key, val in payload.model_dump(exclude={"ingredients"}).items(): setattr(recipe, key, val)
    await session.execute(RecipeIngredient.__table__.delete().where(RecipeIngredient.recipe_id == recipe.id))
    for ing in payload.ingredients: session.add(RecipeIngredient(recipe_id=recipe.id, food_id=ing.food_id, quantity_grams=ing.quantity_grams))
    await session.commit(); await session.refresh(recipe)
    return {**{c.name: getattr(recipe, c.name) for c in Recipe.__table__.columns}, **await recipe_nutrition(session, recipe)}



async def delete_recipe(recipe_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    recipe = await RecipeRepository(session).owned(recipe_id, user.id)
    if not recipe: raise HTTPException(404, "Recipe was not found")
    recipe.deleted_at = datetime.now(timezone.utc); await session.commit()






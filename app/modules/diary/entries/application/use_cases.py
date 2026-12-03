from app.http_context import *
from app.modules.catalog.recipes.domain.nutrition import nutrition_for_weight

from fastapi import APIRouter
from app.core.config import settings
from app.http_context import *

router = APIRouter(prefix=settings.api_prefix, tags=["diary entries"])

async def create_entry(meal_id: UUID, payload: EntryInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    meal = await owned_meal(session, meal_id, user)

    if payload.food_id:
        source = await session.scalar(select(Food).where(Food.id == payload.food_id, Food.user_id == user.id, Food.deleted_at.is_(None)))

        if source is None: raise HTTPException(404, "Food was not found")

        nutrition = {key: getattr(source, f"{key}_per_100g") for key in ("calories", "proteins", "fats", "carbs")}
    else:
        source = await session.scalar(select(Recipe).where(Recipe.id == payload.recipe_id, Recipe.user_id == user.id, Recipe.deleted_at.is_(None)))

        if source is None: raise HTTPException(404, "Recipe was not found")

        nutrition = (await recipe_nutrition(session, source))["nutrition_per_100g"]
        nutrition = {key: nutrition[f"{key}_per_100g"] for key in ("calories", "proteins", "fats", "carbs")}

    entry = DiaryEntry(meal_id=meal.id, food_id=payload.food_id, recipe_id=payload.recipe_id,
        quantity_grams=payload.quantity_grams, **{f"{key}_per_100g_snapshot": value for key, value in nutrition.items()})
    
    session.add(entry); await session.commit(); await session.refresh(entry)

    return {"id": entry.id, "food_id": entry.food_id, "recipe_id": entry.recipe_id,
            "name": source.name,
            "quantity_grams": entry.quantity_grams,
            "nutrition": nutrition_payload(nutrition_for_weight(nutrition, entry.quantity_grams))}



async def list_entries(meal_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    await owned_meal(session, meal_id, user)
    
    entries = (await session.execute(
        select(DiaryEntry, Food.name, Recipe.name)
        .outerjoin(Food, Food.id == DiaryEntry.food_id)
        .outerjoin(Recipe, Recipe.id == DiaryEntry.recipe_id)
        .where(DiaryEntry.meal_id == meal_id)
    )).all()

    return [{"id": e.id, "food_id": e.food_id, "recipe_id": e.recipe_id,
        "name": food_name or recipe_name, "quantity_grams": e.quantity_grams,
        "nutrition": nutrition_payload({key: getattr(e, f"{key}_per_100g_snapshot") * e.quantity_grams / Decimal(100) for key in ("calories", "proteins", "fats", "carbs")})}
        for e, food_name, recipe_name in entries]



async def patch_entry(entry_id: UUID, payload: EntryInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    entry = await owned_entry(session, entry_id, user)

    if payload.food_id != entry.food_id or payload.recipe_id != entry.recipe_id:
        if payload.food_id:
            source = await session.scalar(select(Food).where(Food.id == payload.food_id, Food.user_id == user.id, Food.deleted_at.is_(None)))

            if source is None: raise HTTPException(404, "Food was not found")

            nutrition = {key: getattr(source, f"{key}_per_100g") for key in ("calories", "proteins", "fats", "carbs")}
        else:
            source = await session.scalar(select(Recipe).where(Recipe.id == payload.recipe_id, Recipe.user_id == user.id, Recipe.deleted_at.is_(None)))

            if source is None: raise HTTPException(404, "Recipe was not found")

            n = (await recipe_nutrition(session, source))["nutrition_per_100g"]
            nutrition = {key: n[f"{key}_per_100g"] for key in ("calories", "proteins", "fats", "carbs")}

        entry.food_id, entry.recipe_id = payload.food_id, payload.recipe_id

        for key, val in nutrition.items(): setattr(entry, f"{key}_per_100g_snapshot", val)

    entry.quantity_grams = payload.quantity_grams

    await session.commit(); await session.refresh(entry)

    name = await entry_source_name(session, entry)
    
    return {"id": entry.id, "food_id": entry.food_id, "recipe_id": entry.recipe_id,
        "name": name,
        "quantity_grams": entry.quantity_grams, "nutrition": nutrition_payload({key: getattr(entry, f"{key}_per_100g_snapshot") * entry.quantity_grams / Decimal(100) for key in ("calories", "proteins", "fats", "carbs")})}



async def delete_entry(entry_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    entry = await owned_entry(session, entry_id, user); await session.delete(entry); await session.commit()





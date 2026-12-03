"""Shared adapters used by presentation routers.

This module contains no FastAPI route registration. Routers use it for common
serialization and ownership helpers while persistence remains behind the
application/infrastructure boundary.
"""
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from fastapi import Depends, HTTPException, Query, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db import get_session
from app.core.security import create_access_token
from app.core.security import hash_password, hash_refresh_token, verify_password
from app.models import DiaryDay, DiaryEntry, Food, Meal, Recipe, RecipeIngredient, User
from app.modules.auth.presentation.dependencies import current_user
from app.modules.auth.presentation.schemas import Credentials
from app.modules.catalog.foods.presentation.schemas import FoodInput, FoodPatch
from app.modules.catalog.foods.presentation.responses import FoodResponse
from app.modules.catalog.foods.presentation.responses_page import FoodPage
from app.modules.catalog.foods.infrastructure.repository import FoodRepository
from app.modules.catalog.recipes.presentation.schemas import IngredientInput, RecipeInput
from app.modules.catalog.recipes.presentation.responses import RecipePage, RecipeResponse
from app.modules.diary.days.presentation.schemas import (
    DiaryDayResponse,
    DiaryEntryResponse,
    MealEntityResponse,
    MealResponse,
    NutritionResponse,
)
from app.modules.diary.entries.presentation.schemas import EntryInput
from app.modules.diary.meals.presentation.schemas import MealInput
from app.modules.users.presentation.schemas import Goals, ProfilePatch, UserResponse


def auth_response(user: User) -> dict:
    return {"access_token": create_access_token(user.id), "token_type": "bearer", "user": public_user(user)}


def normalize_phone(phone: str) -> str:
    return "+" + "".join(character for character in phone if character.isdigit())


def public_user(user: User) -> dict:
    return {key: getattr(user, key) for key in (
        "id", "phone", "first_name", "last_name", "middle_name", "gender", "height",
        "weight", "timezone", "avatar_url", "daily_calories_goal", "daily_proteins_goal",
        "daily_fats_goal", "daily_carbs_goal", "created_at", "updated_at",
    )}


def set_refresh(response: Response, token: str) -> None:
    response.set_cookie(
        "refresh_token", token, httponly=True, secure=settings.cookie_secure,
        samesite="lax", path=f"{settings.api_prefix}/auth",
        max_age=settings.refresh_token_days * 86400,
    )


def owner_query(model, user: User, object_id: UUID):
    return select(model).where(model.id == object_id, model.user_id == user.id)

# Приведение нутриентных значений к формату с двумя знаками после запятой
def nutrition_payload(values: dict[str, Decimal]) -> dict:
    return {key: value.quantize(Decimal("0.01")) for key, value in values.items()}

# Расчет суммарной нутриентной ценности рецепта на основе ингредиентов и их количества
async def recipe_nutrition(session: AsyncSession, recipe: Recipe) -> dict:
    rows = (await session.execute(
        select(RecipeIngredient, Food).join(Food, Food.id == RecipeIngredient.food_id)
        .where(RecipeIngredient.recipe_id == recipe.id)
    )).all()

    totals = {key: Decimal(0) for key in ("calories", "proteins", "fats", "carbs")}

    for ingredient, food in rows:
        for key in totals:
            totals[key] += getattr(food, f"{key}_per_100g") * ingredient.quantity_grams / Decimal(100)
    return {
        "nutrition": totals,
        "nutrition_per_100g": {
            f"{key}_per_100g": (value / recipe.total_weight * Decimal(100)).quantize(Decimal("0.01"))
            for key, value in totals.items()
        },
    }

# Получение имени источника записи (еда или рецепт) по идентификатору записи
async def entry_source_name(session: AsyncSession, entry: DiaryEntry) -> str:
    model = Food if entry.food_id is not None else Recipe
    source_id = entry.food_id if entry.food_id is not None else entry.recipe_id

    name = await session.scalar(select(model.name).where(model.id == source_id))

    if name is None:
        raise HTTPException(404, "Entry source was not found")
    return name

# Получение данных дневника за день с расчетом суммарной нутриентной ценности и оставшихся целей
async def day_payload(session: AsyncSession, day: DiaryDay, user: User) -> dict:
    meals = (await session.scalars(
        select(Meal).where(Meal.diary_day_id == day.id).order_by(Meal.sort_order, Meal.created_at)
    )).all()

    meal_results = []
    day_total = {key: Decimal(0) for key in ("calories", "proteins", "fats", "carbs")}
    
    for meal in meals:
        entries = (await session.execute(
            select(DiaryEntry, Food.name, Recipe.name)
            .outerjoin(Food, Food.id == DiaryEntry.food_id)
            .outerjoin(Recipe, Recipe.id == DiaryEntry.recipe_id)
            .where(DiaryEntry.meal_id == meal.id)
        )).all()

        total = {key: Decimal(0) for key in day_total}

        entry_results = []

        for entry, food_name, recipe_name in entries:
            value = {key: getattr(entry, f"{key}_per_100g_snapshot") * entry.quantity_grams / Decimal(100)
                     for key in total}
            
            total = {key: total[key] + value[key] for key in total}

            entry_results.append({"id": entry.id, "food_id": entry.food_id, "recipe_id": entry.recipe_id,
                                  "name": food_name or recipe_name,
                                  "quantity_grams": entry.quantity_grams, "nutrition": nutrition_payload(value)})
            
        day_total = {key: day_total[key] + total[key] for key in total}

        meal_results.append({"id": meal.id, "name": meal.name, "description": meal.description,
                             "icon": meal.icon, "color": meal.color, "sort_order": meal.sort_order,
                             "entries": entry_results, "nutrition": nutrition_payload(total)})
        
    goals = {"calories": user.daily_calories_goal, "proteins": user.daily_proteins_goal,
             "fats": user.daily_fats_goal, "carbs": user.daily_carbs_goal}
    
    remaining = {key: (goals[key] - day_total[key] if goals[key] is not None else None)
                 for key in day_total}
    
    return {"id": day.id, "date": day.date, "meals": meal_results,
            "nutrition": nutrition_payload(day_total), "goals": goals, "remaining": remaining}

# Проверка принадлежности пользователю записи о приеме пищи
async def owned_meal(session: AsyncSession, meal_id: UUID, user: User) -> Meal:
    meal = await session.scalar(select(Meal).join(DiaryDay).where(
        Meal.id == meal_id, DiaryDay.user_id == user.id))
    
    if not meal:
        raise HTTPException(404, "Meal was not found")
    return meal

# Проверка принадлежности пользователю записи дневника
async def owned_entry(session: AsyncSession, entry_id: UUID, user: User) -> DiaryEntry:
    entry = await session.scalar(select(DiaryEntry).join(Meal).join(DiaryDay).where(
        DiaryEntry.id == entry_id, DiaryDay.user_id == user.id))
        
    if not entry:
        raise HTTPException(404, "Diary entry was not found")
    return entry

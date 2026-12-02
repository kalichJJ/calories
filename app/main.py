from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

import jwt
import sentry_sdk
import structlog
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db import engine, get_session
from app.core.logging import configure_logging
from app.core.security import (create_access_token, hash_password, hash_refresh_token,
                               new_refresh_token, verify_password)
from app.models import DiaryDay, DiaryEntry, Food, Meal, Recipe, RecipeIngredient, RefreshSession, User

configure_logging()
log = structlog.get_logger()
if settings.sentry_dsn:
    sentry_sdk.init(dsn=settings.sentry_dsn, environment=settings.environment)


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)


class ErrorBody(BaseModel):
    code: str
    message: str
    details: object | None = None
    request_id: str


def error(status_code: int, code: str, message: str, details: object | None = None) -> JSONResponse:
    return JSONResponse(status_code, {"error": {"code": code, "message": message, "details": details,
                                                "request_id": ""}})


@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("x-request-id", str(uuid4()))
    request.state.request_id = request_id
    structlog.contextvars.bind_contextvars(request_id=request_id)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    structlog.contextvars.clear_contextvars()
    return response


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    mapping = {401: "authentication_required", 403: "permission_denied", 404: "resource_not_found", 409: "conflict"}
    return JSONResponse(exc.status_code, {"error": {"code": mapping.get(exc.status_code, "request_error"),
        "message": str(exc.detail), "details": None, "request_id": getattr(request.state, "request_id", "")}})


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse(422, {"error": {"code": "validation_error", "message": "Request validation failed",
        "details": exc.errors(), "request_id": getattr(request.state, "request_id", "")}})


class DTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Credentials(BaseModel):
    phone: str = Field(min_length=7, max_length=32)
    password: str = Field(min_length=8, max_length=128)


class ProfilePatch(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    middle_name: str | None = None
    gender: str | None = None
    height: Decimal | None = Field(default=None, gt=0, le=300)
    weight: Decimal | None = Field(default=None, gt=0, le=1000)
    timezone: str | None = None
    avatar_url: str | None = None


class Goals(BaseModel):
    daily_calories_goal: Decimal | None = Field(default=None, ge=0)
    daily_proteins_goal: Decimal | None = Field(default=None, ge=0)
    daily_fats_goal: Decimal | None = Field(default=None, ge=0)
    daily_carbs_goal: Decimal | None = Field(default=None, ge=0)


class FoodInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    image_url: str | None = None
    icon: str | None = None
    color: str | None = None
    calories_per_100g: Decimal = Field(ge=0)
    proteins_per_100g: Decimal = Field(ge=0)
    fats_per_100g: Decimal = Field(ge=0)
    carbs_per_100g: Decimal = Field(ge=0)


class FoodPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    image_url: str | None = None
    icon: str | None = None
    color: str | None = None
    calories_per_100g: Decimal | None = Field(default=None, ge=0)
    proteins_per_100g: Decimal | None = Field(default=None, ge=0)
    fats_per_100g: Decimal | None = Field(default=None, ge=0)
    carbs_per_100g: Decimal | None = Field(default=None, ge=0)


class IngredientInput(BaseModel):
    food_id: UUID
    quantity_grams: Decimal = Field(gt=0)


class RecipeInput(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    image_url: str | None = None
    icon: str | None = None
    color: str | None = None
    total_weight: Decimal = Field(gt=0)
    ingredients: list[IngredientInput] = Field(min_length=1)


class EntryInput(BaseModel):
    food_id: UUID | None = None
    recipe_id: UUID | None = None
    quantity_grams: Decimal = Field(gt=0)

    @model_validator(mode="after")
    def exactly_one(self):
        if (self.food_id is None) == (self.recipe_id is None):
            raise ValueError("Exactly one of food_id or recipe_id must be provided")
        return self


class MealInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = None
    icon: str | None = None
    color: str | None = None
    sort_order: int = 0


def normalize_phone(phone: str) -> str:
    return "+" + "".join(c for c in phone if c.isdigit())


async def current_user(request: Request, session: AsyncSession = Depends(get_session)) -> User:
    auth = request.headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "Authentication required")
    try:
        payload = jwt.decode(auth[7:], settings.jwt_secret, algorithms=["HS256"])
        user = await session.get(User, UUID(payload["sub"]))
    except (jwt.PyJWTError, ValueError, KeyError):
        user = None
    if user is None:
        raise HTTPException(401, "Invalid access token")
    return user


def auth_response(user: User, refresh: str) -> dict:
    return {"access_token": create_access_token(user.id), "token_type": "bearer",
            "user": public_user(user)}


def public_user(user: User) -> dict:
    return {key: getattr(user, key) for key in ("id", "phone", "first_name", "last_name", "middle_name",
        "gender", "height", "weight", "timezone", "avatar_url", "daily_calories_goal",
        "daily_proteins_goal", "daily_fats_goal", "daily_carbs_goal", "created_at", "updated_at")}


def set_refresh(response: Response, token: str) -> None:
    response.set_cookie("refresh_token", token, httponly=True, secure=settings.cookie_secure,
                        samesite="lax", path=f"{settings.api_prefix}/auth", max_age=settings.refresh_token_days * 86400)


@app.get("/health/live", tags=["health"])
async def live():
    return {"status": "ok"}


@app.get("/health/ready", tags=["health"])
async def ready(session: AsyncSession = Depends(get_session)):
    await session.execute(text("SELECT 1"))
    return {"status": "ok"}


@app.post(f"{settings.api_prefix}/auth/register", status_code=201, tags=["auth"])
async def register(payload: Credentials, response: Response, session: AsyncSession = Depends(get_session)):
    phone = normalize_phone(payload.phone)
    user = User(phone=phone, password_hash=hash_password(payload.password))
    session.add(user)
    try:
        await session.flush()
        token = new_refresh_token()
        session.add(RefreshSession(user_id=user.id, token_hash=hash_refresh_token(token),
            expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days)))
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "Phone number is already registered") from None
    set_refresh(response, token)
    return auth_response(user, token)


@app.post(f"{settings.api_prefix}/auth/login", tags=["auth"])
async def login(payload: Credentials, response: Response, session: AsyncSession = Depends(get_session)):
    user = await session.scalar(select(User).where(User.phone == normalize_phone(payload.phone)))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid phone number or password")
    token = new_refresh_token()
    session.add(RefreshSession(user_id=user.id, token_hash=hash_refresh_token(token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.refresh_token_days)))
    await session.commit()
    set_refresh(response, token)
    return auth_response(user, token)


@app.post(f"{settings.api_prefix}/auth/refresh", tags=["auth"])
async def refresh(request: Request, response: Response, session: AsyncSession = Depends(get_session)):
    token = request.cookies.get("refresh_token")
    old = await session.scalar(select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(token or "")))
    now = datetime.now(timezone.utc)
    if old is None or old.revoked or old.expires_at <= now:
        raise HTTPException(401, "Invalid or expired refresh token")
    old.revoked = True
    user = await session.get(User, old.user_id)
    assert user is not None
    next_token = new_refresh_token()
    session.add(RefreshSession(user_id=user.id, token_hash=hash_refresh_token(next_token),
        expires_at=now + timedelta(days=settings.refresh_token_days)))
    await session.commit()
    set_refresh(response, next_token)
    return auth_response(user, next_token)


@app.post(f"{settings.api_prefix}/auth/logout", status_code=204, tags=["auth"])
async def logout(request: Request, response: Response, session: AsyncSession = Depends(get_session)):
    token = request.cookies.get("refresh_token")
    item = await session.scalar(select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(token or "")))
    if item:
        item.revoked = True
        await session.commit()
    response.delete_cookie("refresh_token", path=f"{settings.api_prefix}/auth")
    response.status_code = 204


@app.post(f"{settings.api_prefix}/auth/logout-all", status_code=204, tags=["auth"])
async def logout_all(response: Response, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.scalars(select(RefreshSession).where(RefreshSession.user_id == user.id,
                                                               RefreshSession.revoked.is_(False)))).all()
    for row in rows:
        row.revoked = True
    await session.commit()
    response.delete_cookie("refresh_token", path=f"{settings.api_prefix}/auth")
    response.status_code = 204


@app.get(f"{settings.api_prefix}/auth/me", tags=["auth"])
@app.get(f"{settings.api_prefix}/users/me", tags=["users"])
async def get_me(user: User = Depends(current_user)):
    return public_user(user)


@app.patch(f"{settings.api_prefix}/users/me", tags=["users"])
async def update_me(payload: ProfilePatch, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(user, key, value)
    await session.commit()
    await session.refresh(user)
    return public_user(user)


@app.get(f"{settings.api_prefix}/users/me/goals", tags=["users"])
async def get_goals(user: User = Depends(current_user)):
    return Goals.model_validate(user)


@app.put(f"{settings.api_prefix}/users/me/goals", tags=["users"])
async def put_goals(payload: Goals, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    for key, value in payload.model_dump().items():
        setattr(user, key, value)
    await session.commit()
    return payload


def owner_query(model, user: User, object_id: UUID):
    return select(model).where(model.id == object_id, model.user_id == user.id)


@app.get(f"{settings.api_prefix}/foods", tags=["foods"])
async def list_foods(q: str | None = None, offset: int = 0, limit: int = Query(default=50, ge=1, le=100),
                    sort: str = "name", user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    stmt = select(Food).where(Food.user_id == user.id, Food.deleted_at.is_(None))
    if q:
        stmt = stmt.where(Food.name.ilike(f"%{q}%"))
    if sort not in {"name", "-name", "created_at", "-created_at"}:
        raise HTTPException(422, "Unsupported sort field")
    column = Food.name if sort.lstrip("-") == "name" else Food.created_at
    stmt = stmt.order_by(column.desc() if sort.startswith("-") else column.asc()).offset(offset).limit(limit)
    return {"items": (await session.scalars(stmt)).all(), "offset": offset, "limit": limit}


@app.post(f"{settings.api_prefix}/foods", status_code=201, tags=["foods"])
async def create_food(payload: FoodInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    food = Food(user_id=user.id, **payload.model_dump())
    session.add(food)
    await session.commit()
    await session.refresh(food)
    return food


@app.get(f"{settings.api_prefix}/foods/{{food_id}}", tags=["foods"])
async def get_food(food_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    food = await session.scalar(owner_query(Food, user, food_id).where(Food.deleted_at.is_(None)))
    if not food: raise HTTPException(404, "Food was not found")
    return food


@app.patch(f"{settings.api_prefix}/foods/{{food_id}}", tags=["foods"])
async def update_food(food_id: UUID, payload: FoodPatch, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    food = await session.scalar(owner_query(Food, user, food_id).where(Food.deleted_at.is_(None)))
    if not food: raise HTTPException(404, "Food was not found")
    for key, val in payload.model_dump(exclude_unset=True).items(): setattr(food, key, val)
    await session.commit(); await session.refresh(food)
    return food


@app.delete(f"{settings.api_prefix}/foods/{{food_id}}", status_code=204, tags=["foods"])
async def delete_food(food_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    food = await session.scalar(owner_query(Food, user, food_id).where(Food.deleted_at.is_(None)))
    if not food: raise HTTPException(404, "Food was not found")
    food.deleted_at = datetime.now(timezone.utc); await session.commit()


async def recipe_nutrition(session: AsyncSession, recipe: Recipe) -> dict:
    rows = (await session.execute(select(RecipeIngredient, Food).join(Food, Food.id == RecipeIngredient.food_id)
        .where(RecipeIngredient.recipe_id == recipe.id))).all()
    totals = {key: Decimal(0) for key in ("calories", "proteins", "fats", "carbs")}
    for ing, food in rows:
        for key in totals:
            totals[key] += getattr(food, f"{key}_per_100g") * ing.quantity_grams / Decimal(100)
    per100 = {f"{key}_per_100g": (val / recipe.total_weight * Decimal(100)).quantize(Decimal("0.01")) for key, val in totals.items()}
    return {"nutrition": totals, "nutrition_per_100g": per100}


@app.get(f"{settings.api_prefix}/recipes", tags=["recipes"])
async def list_recipes(offset: int = 0, limit: int = 50, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    recipes = (await session.scalars(select(Recipe).where(Recipe.user_id == user.id, Recipe.deleted_at.is_(None)).offset(offset).limit(min(limit, 100)))).all()
    return {"items": [{**{c.name: getattr(r, c.name) for c in Recipe.__table__.columns}, **await recipe_nutrition(session, r)} for r in recipes], "offset": offset, "limit": min(limit, 100)}


@app.post(f"{settings.api_prefix}/recipes", status_code=201, tags=["recipes"])
async def create_recipe(payload: RecipeInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    recipe = Recipe(user_id=user.id, **payload.model_dump(exclude={"ingredients"}))
    session.add(recipe); await session.flush()
    for ing in payload.ingredients:
        food = await session.scalar(select(Food).where(Food.id == ing.food_id, Food.user_id == user.id, Food.deleted_at.is_(None)))
        if food is None: raise HTTPException(404, "Ingredient food was not found")
        session.add(RecipeIngredient(recipe_id=recipe.id, food_id=food.id, quantity_grams=ing.quantity_grams))
    await session.commit(); await session.refresh(recipe)
    return {**{c.name: getattr(recipe, c.name) for c in Recipe.__table__.columns}, **await recipe_nutrition(session, recipe)}


@app.get(f"{settings.api_prefix}/recipes/{{recipe_id}}", tags=["recipes"])
async def get_recipe(recipe_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    recipe = await session.scalar(owner_query(Recipe, user, recipe_id).where(Recipe.deleted_at.is_(None)))
    if not recipe: raise HTTPException(404, "Recipe was not found")
    ingredients = (await session.execute(select(RecipeIngredient, Food).join(Food).where(RecipeIngredient.recipe_id == recipe.id))).all()
    return {**{c.name: getattr(recipe, c.name) for c in Recipe.__table__.columns}, "ingredients": [{"food": food, "quantity_grams": ing.quantity_grams} for ing, food in ingredients], **await recipe_nutrition(session, recipe)}


@app.patch(f"{settings.api_prefix}/recipes/{{recipe_id}}", tags=["recipes"])
async def update_recipe(recipe_id: UUID, payload: RecipeInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    recipe = await session.scalar(owner_query(Recipe, user, recipe_id).where(Recipe.deleted_at.is_(None)))
    if not recipe: raise HTTPException(404, "Recipe was not found")
    foods = (await session.scalars(select(Food).where(Food.id.in_([i.food_id for i in payload.ingredients]), Food.user_id == user.id, Food.deleted_at.is_(None)))).all()
    if len(foods) != len({i.food_id for i in payload.ingredients}): raise HTTPException(404, "Ingredient food was not found")
    for key, val in payload.model_dump(exclude={"ingredients"}).items(): setattr(recipe, key, val)
    await session.execute(RecipeIngredient.__table__.delete().where(RecipeIngredient.recipe_id == recipe.id))
    for ing in payload.ingredients: session.add(RecipeIngredient(recipe_id=recipe.id, food_id=ing.food_id, quantity_grams=ing.quantity_grams))
    await session.commit(); await session.refresh(recipe)
    return {**{c.name: getattr(recipe, c.name) for c in Recipe.__table__.columns}, **await recipe_nutrition(session, recipe)}


@app.delete(f"{settings.api_prefix}/recipes/{{recipe_id}}", status_code=204, tags=["recipes"])
async def delete_recipe(recipe_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    recipe = await session.scalar(owner_query(Recipe, user, recipe_id).where(Recipe.deleted_at.is_(None)))
    if not recipe: raise HTTPException(404, "Recipe was not found")
    recipe.deleted_at = datetime.now(timezone.utc); await session.commit()


def nutrition_payload(values: dict[str, Decimal]) -> dict:
    return {key: value.quantize(Decimal("0.01")) for key, value in values.items()}


async def day_payload(session: AsyncSession, day: DiaryDay, user: User) -> dict:
    meals = (await session.scalars(select(Meal).where(Meal.diary_day_id == day.id).order_by(Meal.sort_order, Meal.created_at))).all()
    meal_results = []
    day_total = {key: Decimal(0) for key in ("calories", "proteins", "fats", "carbs")}
    for meal in meals:
        entries = (await session.scalars(select(DiaryEntry).where(DiaryEntry.meal_id == meal.id))).all()
        total = {key: Decimal(0) for key in day_total}
        entry_results = []
        for ent in entries:
            value = {key: getattr(ent, f"{key}_per_100g_snapshot") * ent.quantity_grams / Decimal(100) for key in total}
            total = {key: total[key] + value[key] for key in total}
            entry_results.append({"id": ent.id, "food_id": ent.food_id, "recipe_id": ent.recipe_id,
                "quantity_grams": ent.quantity_grams, "nutrition": nutrition_payload(value)})
        day_total = {key: day_total[key] + total[key] for key in total}
        meal_results.append({"id": meal.id, "name": meal.name, "description": meal.description,
            "icon": meal.icon, "color": meal.color, "sort_order": meal.sort_order,
            "entries": entry_results, "nutrition": nutrition_payload(total)})
    goals = {"calories": user.daily_calories_goal, "proteins": user.daily_proteins_goal,
             "fats": user.daily_fats_goal, "carbs": user.daily_carbs_goal}
    remaining = {key: (goals[key] - day_total[key] if goals[key] is not None else None) for key in day_total}
    return {"id": day.id, "date": day.date, "meals": meal_results, "nutrition": nutrition_payload(day_total), "goals": goals, "remaining": remaining}


@app.get(f"{settings.api_prefix}/diary-days", tags=["diary"])
async def get_or_create_day(day_date: date = Query(alias="date"), user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = await session.scalar(select(DiaryDay).where(DiaryDay.user_id == user.id, DiaryDay.date == day_date))
    if day is None:
        day = DiaryDay(user_id=user.id, date=day_date); session.add(day)
        try: await session.commit()
        except IntegrityError:
            await session.rollback(); day = await session.scalar(select(DiaryDay).where(DiaryDay.user_id == user.id, DiaryDay.date == day_date))
    return await day_payload(session, day, user)


@app.post(f"{settings.api_prefix}/diary-days", status_code=201, tags=["diary"])
async def create_day(day_date: date = Query(alias="date"), user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = DiaryDay(user_id=user.id, date=day_date); session.add(day)
    try: await session.commit()
    except IntegrityError:
        await session.rollback(); raise HTTPException(409, "Diary day already exists") from None
    return await day_payload(session, day, user)


@app.get(f"{settings.api_prefix}/diary-days/{{day_id}}", tags=["diary"])
async def get_day(day_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = await session.scalar(owner_query(DiaryDay, user, day_id))
    if not day: raise HTTPException(404, "Diary day was not found")
    return await day_payload(session, day, user)


@app.post(f"{settings.api_prefix}/diary-days/{{day_id}}/meals", status_code=201, tags=["meals"])
async def create_meal(day_id: UUID, payload: MealInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = await session.scalar(owner_query(DiaryDay, user, day_id))
    if not day: raise HTTPException(404, "Diary day was not found")
    meal = Meal(diary_day_id=day.id, **payload.model_dump()); session.add(meal); await session.commit(); await session.refresh(meal)
    return meal


@app.get(f"{settings.api_prefix}/diary-days/{{day_id}}/meals", tags=["meals"])
async def list_meals(day_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = await session.scalar(owner_query(DiaryDay, user, day_id))
    if not day: raise HTTPException(404, "Diary day was not found")
    result = await day_payload(session, day, user)
    return result["meals"]


async def owned_meal(session: AsyncSession, meal_id: UUID, user: User) -> Meal:
    meal = await session.scalar(select(Meal).join(DiaryDay).where(Meal.id == meal_id, DiaryDay.user_id == user.id))
    if not meal: raise HTTPException(404, "Meal was not found")
    return meal


@app.patch(f"{settings.api_prefix}/meals/{{meal_id}}", tags=["meals"])
async def patch_meal(meal_id: UUID, payload: MealInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    meal = await owned_meal(session, meal_id, user)
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(meal, key, value)
    await session.commit(); await session.refresh(meal); return meal


@app.patch(f"{settings.api_prefix}/meals/{{meal_id}}/order", tags=["meals"])
async def order_meal(meal_id: UUID, sort_order: int, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    meal = await owned_meal(session, meal_id, user); meal.sort_order = sort_order
    await session.commit(); return {"id": meal.id, "sort_order": meal.sort_order}


@app.delete(f"{settings.api_prefix}/meals/{{meal_id}}", status_code=204, tags=["meals"])
async def delete_meal(meal_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    meal = await owned_meal(session, meal_id, user); await session.delete(meal); await session.commit()


@app.post(f"{settings.api_prefix}/meals/{{meal_id}}/entries", status_code=201, tags=["diary entries"])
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
    return {"id": entry.id, "food_id": entry.food_id, "recipe_id": entry.recipe_id, "quantity_grams": entry.quantity_grams,
            "nutrition": nutrition_payload({key: value * entry.quantity_grams / Decimal(100) for key, value in nutrition.items()})}


@app.get(f"{settings.api_prefix}/meals/{{meal_id}}/entries", tags=["diary entries"])
async def list_entries(meal_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    await owned_meal(session, meal_id, user)
    entries = (await session.scalars(select(DiaryEntry).where(DiaryEntry.meal_id == meal_id))).all()
    return [{"id": e.id, "food_id": e.food_id, "recipe_id": e.recipe_id, "quantity_grams": e.quantity_grams,
        "nutrition": nutrition_payload({key: getattr(e, f"{key}_per_100g_snapshot") * e.quantity_grams / Decimal(100) for key in ("calories", "proteins", "fats", "carbs")})} for e in entries]


async def owned_entry(session: AsyncSession, entry_id: UUID, user: User) -> DiaryEntry:
    entry = await session.scalar(select(DiaryEntry).join(Meal).join(DiaryDay).where(DiaryEntry.id == entry_id, DiaryDay.user_id == user.id))
    if not entry: raise HTTPException(404, "Diary entry was not found")
    return entry


@app.patch(f"{settings.api_prefix}/entries/{{entry_id}}", tags=["diary entries"])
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
    return {"id": entry.id, "food_id": entry.food_id, "recipe_id": entry.recipe_id,
        "quantity_grams": entry.quantity_grams, "nutrition": nutrition_payload({key: getattr(entry, f"{key}_per_100g_snapshot") * entry.quantity_grams / Decimal(100) for key in ("calories", "proteins", "fats", "carbs")})}


@app.delete(f"{settings.api_prefix}/entries/{{entry_id}}", status_code=204, tags=["diary entries"])
async def delete_entry(entry_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    entry = await owned_entry(session, entry_id, user); await session.delete(entry); await session.commit()

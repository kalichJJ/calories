from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID, uuid4

import sentry_sdk
import structlog
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.db import engine, get_session
from app.core.logging import configure_logging
from app.core.security import (create_access_token, hash_password, hash_refresh_token,
                               verify_password)
from app.modules.catalog.recipes.domain.nutrition import (
    NUTRIENT_KEYS,
    empty_nutrition,
    nutrition_for_weight,
    rounded_nutrition,
)
from app.modules.auth.presentation.schemas import Credentials
from app.modules.auth.presentation.responses import AuthResponse
from app.modules.auth.presentation.dependencies import current_user
from app.modules.catalog.foods.presentation.schemas import FoodInput, FoodPatch
from app.modules.catalog.foods.presentation.responses import FoodResponse
from app.modules.catalog.foods.presentation.responses_page import FoodPage
from app.modules.catalog.foods.infrastructure.repository import FoodRepository
from app.modules.catalog.recipes.presentation.schemas import IngredientInput, RecipeInput
from app.modules.catalog.recipes.presentation.responses import RecipePage, RecipeResponse
from app.modules.catalog.recipes.infrastructure.repository import RecipeRepository
from app.modules.diary.entries.presentation.schemas import EntryInput
from app.modules.diary.days.presentation.schemas import DiaryDayResponse, DiaryEntryResponse, MealEntityResponse, MealResponse
from app.modules.diary.meals.presentation.schemas import MealInput
from app.modules.users.presentation.schemas import Goals, ProfilePatch, UserResponse
from app.modules.health.presentation.router import router as health_router
from app.http_context import nutrition_payload
from app.modules.auth.presentation.router import router as auth_router
from app.modules.users.presentation.router import router as users_router
from app.modules.catalog.foods.presentation.router import router as foods_router
from app.modules.catalog.recipes.presentation.router import router as recipes_router
from app.modules.diary.days.presentation.router import router as days_router
from app.modules.diary.meals.presentation.router import router as meals_router
from app.modules.diary.entries.presentation.router import router as entries_router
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
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(foods_router)
app.include_router(recipes_router)
app.include_router(days_router)
app.include_router(meals_router)
app.include_router(entries_router)


class ErrorBody(BaseModel):
    code: str
    message: str
    details: object | None = None
    request_id: str


def error(status_code: int, code: str, message: str, details: object | None = None) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message, "details": details,
                                    "request_id": ""}}, status_code=status_code)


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
    return JSONResponse({"error": {"code": mapping.get(exc.status_code, "request_error"),
        "message": str(exc.detail), "details": None, "request_id": getattr(request.state, "request_id", "")}},
        status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    return JSONResponse({"error": {"code": "validation_error", "message": "Request validation failed",
        "details": exc.errors(), "request_id": getattr(request.state, "request_id", "")}}, status_code=422)


class DTO(BaseModel):
    model_config = ConfigDict(from_attributes=True)



from decimal import Decimal

from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID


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
    model_config = {"from_attributes": True}
    daily_calories_goal: Decimal | None = Field(default=None, ge=0)
    daily_proteins_goal: Decimal | None = Field(default=None, ge=0)
    daily_fats_goal: Decimal | None = Field(default=None, ge=0)
    daily_carbs_goal: Decimal | None = Field(default=None, ge=0)


class UserResponse(BaseModel):
    model_config = {"from_attributes": True}
    id: UUID
    phone: str
    first_name: str | None = None
    last_name: str | None = None
    middle_name: str | None = None
    gender: str | None = None
    height: Decimal | None = None
    weight: Decimal | None = None
    timezone: str
    avatar_url: str | None = None
    daily_calories_goal: Decimal | None = None
    daily_proteins_goal: Decimal | None = None
    daily_fats_goal: Decimal | None = None
    daily_carbs_goal: Decimal | None = None
    created_at: datetime
    updated_at: datetime

from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as PGUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def id_column() -> Mapped[UUID]:
    return mapped_column(PGUUID(as_uuid=True), primary_key=True, default=uuid4)


class Timestamped:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class User(Timestamped, Base):
    __tablename__ = "users"
    id: Mapped[UUID] = id_column()
    phone: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    first_name: Mapped[str | None] = mapped_column(String(100))
    last_name: Mapped[str | None] = mapped_column(String(100))
    middle_name: Mapped[str | None] = mapped_column(String(100))
    gender: Mapped[str | None] = mapped_column(String(20))
    height: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    weight: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    avatar_url: Mapped[str | None] = mapped_column(String(2048))
    daily_calories_goal: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    daily_proteins_goal: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    daily_fats_goal: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    daily_carbs_goal: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))


class RefreshSession(Timestamped, Base):
    __tablename__ = "refresh_sessions"
    id: Mapped[UUID] = id_column()
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)


class Food(Timestamped, Base):
    __tablename__ = "foods"
    __table_args__ = (CheckConstraint("calories_per_100g >= 0 AND proteins_per_100g >= 0 AND fats_per_100g >= 0 AND carbs_per_100g >= 0"),)
    id: Mapped[UUID] = id_column()
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(2048))
    icon: Mapped[str | None] = mapped_column(String(64))
    color: Mapped[str | None] = mapped_column(String(32))
    calories_per_100g: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    proteins_per_100g: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    fats_per_100g: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    carbs_per_100g: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Recipe(Timestamped, Base):
    __tablename__ = "recipes"
    __table_args__ = (CheckConstraint("total_weight > 0"),)
    id: Mapped[UUID] = id_column()
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    description: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(2048))
    icon: Mapped[str | None] = mapped_column(String(64))
    color: Mapped[str | None] = mapped_column(String(32))
    total_weight: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"
    __table_args__ = (CheckConstraint("quantity_grams > 0"),)
    id: Mapped[UUID] = id_column()
    recipe_id: Mapped[UUID] = mapped_column(ForeignKey("recipes.id", ondelete="CASCADE"), index=True)
    food_id: Mapped[UUID] = mapped_column(ForeignKey("foods.id"), index=True)
    quantity_grams: Mapped[Decimal] = mapped_column(Numeric(10, 2))


class DiaryDay(Timestamped, Base):
    __tablename__ = "diary_days"
    __table_args__ = (UniqueConstraint("user_id", "date"),)
    id: Mapped[UUID] = id_column()
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    date: Mapped[date] = mapped_column(Date)


class Meal(Timestamped, Base):
    __tablename__ = "meals"
    __table_args__ = (UniqueConstraint("id", "diary_day_id"),)
    id: Mapped[UUID] = id_column()
    diary_day_id: Mapped[UUID] = mapped_column(ForeignKey("diary_days.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    icon: Mapped[str | None] = mapped_column(String(64))
    color: Mapped[str | None] = mapped_column(String(32))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class DiaryEntry(Timestamped, Base):
    __tablename__ = "diary_entries"
    __table_args__ = (
        CheckConstraint("(food_id IS NOT NULL AND recipe_id IS NULL) OR (food_id IS NULL AND recipe_id IS NOT NULL)", name="ck_entry_one_source"),
        CheckConstraint("quantity_grams > 0", name="ck_entry_positive_quantity"),
        Index("ix_entries_meal", "meal_id"),
    )
    id: Mapped[UUID] = id_column()
    meal_id: Mapped[UUID] = mapped_column(ForeignKey("meals.id", ondelete="CASCADE"), index=True)
    food_id: Mapped[UUID | None] = mapped_column(ForeignKey("foods.id"))
    recipe_id: Mapped[UUID | None] = mapped_column(ForeignKey("recipes.id"))
    quantity_grams: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    calories_per_100g_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    proteins_per_100g_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    fats_per_100g_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    carbs_per_100g_snapshot: Mapped[Decimal] = mapped_column(Numeric(10, 2))

from app.http_context import *

from fastapi import APIRouter
from app.core.config import settings
from app.http_context import *

router = APIRouter(prefix=f"{settings.api_prefix}/foods", tags=["foods"])


def soft_delete_food(food: Food) -> None:
    food.deleted_at = datetime.now(timezone.utc)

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



async def create_food(payload: FoodInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    food = Food(user_id=user.id, **payload.model_dump())
    session.add(food)
    await session.commit()
    await session.refresh(food)
    return food



async def get_food(food_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    food = await FoodRepository(session).owned(food_id, user.id)
    if not food: raise HTTPException(404, "Food was not found")
    return food



async def update_food(food_id: UUID, payload: FoodPatch, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    food = await FoodRepository(session).owned(food_id, user.id)
    if not food: raise HTTPException(404, "Food was not found")
    for key, val in payload.model_dump(exclude_unset=True).items(): setattr(food, key, val)
    await session.commit(); await session.refresh(food)
    return food



async def delete_food(food_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    food = await FoodRepository(session).owned(food_id, user.id)
    if not food: raise HTTPException(404, "Food was not found")
    soft_delete_food(food); await session.commit()






from app.http_context import *

from fastapi import APIRouter
from app.core.config import settings
from app.http_context import *

router = APIRouter(prefix=settings.api_prefix, tags=["meals"])

async def create_meal(day_id: UUID, payload: MealInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = await session.scalar(owner_query(DiaryDay, user, day_id))
    if not day: raise HTTPException(404, "Diary day was not found")
    meal = Meal(diary_day_id=day.id, **payload.model_dump()); session.add(meal); await session.commit(); await session.refresh(meal)
    return meal



async def list_meals(day_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = await session.scalar(owner_query(DiaryDay, user, day_id))
    if not day: raise HTTPException(404, "Diary day was not found")
    result = await day_payload(session, day, user)
    return result["meals"]



async def patch_meal(meal_id: UUID, payload: MealInput, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    meal = await owned_meal(session, meal_id, user)
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(meal, key, value)
    await session.commit(); await session.refresh(meal); return meal



async def order_meal(meal_id: UUID, sort_order: int, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    meal = await owned_meal(session, meal_id, user); meal.sort_order = sort_order
    await session.commit(); return {"id": meal.id, "sort_order": meal.sort_order}



async def delete_meal(meal_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    meal = await owned_meal(session, meal_id, user); await session.delete(meal); await session.commit()






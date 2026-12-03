from datetime import date

from app.http_context import *

from fastapi import APIRouter
from app.core.config import settings
from app.http_context import *

router = APIRouter(prefix=f"{settings.api_prefix}/diary-days", tags=["diary"])

async def get_or_create_day(day_date: date = Query(alias="date"), user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = await session.scalar(select(DiaryDay).where(DiaryDay.user_id == user.id, DiaryDay.date == day_date))

    if day is None:
        day = DiaryDay(user_id=user.id, date=day_date); session.add(day)

        try: await session.commit()
        except IntegrityError:
            await session.rollback(); day = await session.scalar(select(DiaryDay).where(DiaryDay.user_id == user.id, DiaryDay.date == day_date))
            
    return await day_payload(session, day, user)



async def create_day(day_date: date = Query(alias="date"), user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = DiaryDay(user_id=user.id, date=day_date); session.add(day)

    try: await session.commit()
    except IntegrityError:
        await session.rollback(); raise HTTPException(409, "Diary day already exists") from None
    
    return await day_payload(session, day, user)



async def get_day(day_id: UUID, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    day = await session.scalar(owner_query(DiaryDay, user, day_id))

    if not day: raise HTTPException(404, "Diary day was not found")

    return await day_payload(session, day, user)






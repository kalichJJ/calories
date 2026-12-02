from sqlalchemy import select

from app.models import DiaryDay


class DiaryDayRepository:
    def __init__(self, session):
        self.session = session

    async def owned(self, day_id, user_id):
        return await self.session.scalar(
            select(DiaryDay).where(DiaryDay.id == day_id, DiaryDay.user_id == user_id)
        )

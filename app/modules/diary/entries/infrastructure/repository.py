from sqlalchemy import select

from app.models import DiaryDay, DiaryEntry, Meal


class DiaryEntryRepository:
    def __init__(self, session):
        self.session = session

    async def owned(self, entry_id, user_id):
        return await self.session.scalar(
            select(DiaryEntry)
            .join(Meal)
            .join(DiaryDay)
            .where(DiaryEntry.id == entry_id, DiaryDay.user_id == user_id)
        )

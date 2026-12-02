from sqlalchemy import select

from app.models import Food


class FoodRepository:
    def __init__(self, session):
        self.session = session

    async def owned(self, food_id, user_id, include_deleted: bool = False):
        statement = select(Food).where(Food.id == food_id, Food.user_id == user_id)
        if not include_deleted:
            statement = statement.where(Food.deleted_at.is_(None))
        return await self.session.scalar(statement)

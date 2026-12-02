from sqlalchemy import select

from app.models import Recipe


class RecipeRepository:
    def __init__(self, session):
        self.session = session

    async def owned(self, recipe_id, user_id, include_deleted: bool = False):
        statement = select(Recipe).where(Recipe.id == recipe_id, Recipe.user_id == user_id)
        if not include_deleted:
            statement = statement.where(Recipe.deleted_at.is_(None))
        return await self.session.scalar(statement)

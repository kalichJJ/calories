from sqlalchemy import select

from app.models import RefreshSession


class RefreshSessionRepository:
    def __init__(self, session):
        self.session = session

    async def by_hash(self, token_hash: str):
        return await self.session.scalar(
            select(RefreshSession).where(RefreshSession.token_hash == token_hash)
        )

    async def active_for_user(self, user_id):
        return (
            await self.session.scalars(
                select(RefreshSession).where(
                    RefreshSession.user_id == user_id,
                    RefreshSession.revoked.is_(False),
                )
            )
        ).all()

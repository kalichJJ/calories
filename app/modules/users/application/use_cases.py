from app.http_context import *

from fastapi import APIRouter
from app.core.config import settings
from app.http_context import *

router = APIRouter(prefix=f"{settings.api_prefix}/users", tags=["users"])


def apply_profile_changes(user: User, changes: dict) -> None:
    for key, value in changes.items():
        setattr(user, key, value)


async def get_me(user: User = Depends(current_user)):
    return public_user(user)

async def update_me(payload: ProfilePatch, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    apply_profile_changes(user, payload.model_dump(exclude_unset=True))
    await session.commit()
    await session.refresh(user)
    return public_user(user)



async def get_goals(user: User = Depends(current_user)):
    return Goals.model_validate(user)



async def put_goals(payload: Goals, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    for key, value in payload.model_dump().items():
        setattr(user, key, value)
    await session.commit()
    return payload






from app.http_context import *
from app.modules.auth.application.services import build_refresh_session

from fastapi import APIRouter
from app.core.config import settings
from app.http_context import *

router = APIRouter(prefix=f"{settings.api_prefix}/auth", tags=["auth"])

async def register(payload: Credentials, response: Response, session: AsyncSession = Depends(get_session)):
    phone = normalize_phone(payload.phone)
    user = User(phone=phone, password_hash=hash_password(payload.password))
    session.add(user)
    try:
        await session.flush()
        token, refresh_session = build_refresh_session(user.id)
        session.add(refresh_session)
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(409, "Phone number is already registered") from None
    set_refresh(response, token)
    return auth_response(user)



async def login(payload: Credentials, response: Response, session: AsyncSession = Depends(get_session)):
    user = await session.scalar(select(User).where(User.phone == normalize_phone(payload.phone)))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, "Invalid phone number or password")
    token, refresh_session = build_refresh_session(user.id)
    session.add(refresh_session)
    await session.commit()
    set_refresh(response, token)
    return auth_response(user)



async def refresh(request: Request, response: Response, session: AsyncSession = Depends(get_session)):
    token = request.cookies.get("refresh_token")
    old = await session.scalar(select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(token or "")))
    now = datetime.now(timezone.utc)
    if old is None or old.revoked or old.expires_at <= now:
        raise HTTPException(401, "Invalid or expired refresh token")
    old.revoked = True
    user = await session.get(User, old.user_id)
    assert user is not None
    next_token, refresh_session = build_refresh_session(user.id)
    refresh_session.expires_at = now + timedelta(days=settings.refresh_token_days)
    session.add(refresh_session)
    await session.commit()
    set_refresh(response, next_token)
    return auth_response(user)



async def logout(request: Request, response: Response, session: AsyncSession = Depends(get_session)):
    token = request.cookies.get("refresh_token")
    item = await session.scalar(select(RefreshSession).where(RefreshSession.token_hash == hash_refresh_token(token or "")))
    if item:
        item.revoked = True
        await session.commit()
    response.delete_cookie("refresh_token", path=f"{settings.api_prefix}/auth")
    response.status_code = 204



async def logout_all(response: Response, user: User = Depends(current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.scalars(select(RefreshSession).where(RefreshSession.user_id == user.id,
                                                               RefreshSession.revoked.is_(False)))).all()
    for row in rows:
        row.revoked = True
    await session.commit()
    response.delete_cookie("refresh_token", path=f"{settings.api_prefix}/auth")
    response.status_code = 204



async def get_me(user: User = Depends(current_user)):
    return public_user(user)






from datetime import datetime, timedelta, timezone
from uuid import UUID

from app.core.config import settings
from app.core.security import hash_refresh_token, new_refresh_token
from app.models import RefreshSession


def build_refresh_session(user_id: UUID) -> tuple[str, RefreshSession]:
    token = new_refresh_token()
    refresh_session = RefreshSession(
        user_id=user_id,
        token_hash=hash_refresh_token(token),
        expires_at=datetime.now(timezone.utc)
        + timedelta(days=settings.refresh_token_days),
    )
    return token, refresh_session

from pydantic import BaseModel

from app.modules.users.presentation.schemas import UserResponse


class AuthResponse(BaseModel):
    access_token: str
    token_type: str
    user: UserResponse

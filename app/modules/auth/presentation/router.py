from fastapi import APIRouter
from app.core.config import settings
from app.modules.auth.application.use_cases import register, login, refresh, logout, logout_all, get_me
from app.modules.auth.presentation.responses import AuthResponse
from app.modules.users.presentation.schemas import UserResponse

router = APIRouter(prefix=f"{settings.api_prefix}/auth", tags=["auth"])

router.add_api_route("/register", register, methods=["POST"], response_model=AuthResponse, status_code=201)
router.add_api_route("/login", login, methods=["POST"], response_model=AuthResponse)
router.add_api_route("/refresh", refresh, methods=["POST"], response_model=AuthResponse)
router.add_api_route("/logout", logout, methods=["POST"], status_code=204)
router.add_api_route("/logout-all", logout_all, methods=["POST"], status_code=204)
router.add_api_route("/me", get_me, methods=["GET"], response_model=UserResponse)



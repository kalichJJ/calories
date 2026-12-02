from fastapi import APIRouter
from app.core.config import settings
from app.modules.users.application.use_cases import get_me, update_me, get_goals, put_goals
from app.modules.users.presentation.schemas import UserResponse, Goals

router = APIRouter(prefix=f"{settings.api_prefix}/users", tags=["users"])

router.add_api_route("/me", get_me, methods=["GET"], response_model=UserResponse)
router.add_api_route("/me", update_me, methods=["PATCH"], response_model=UserResponse)
router.add_api_route("/me/goals", get_goals, methods=["GET"], response_model=Goals)
router.add_api_route("/me/goals", put_goals, methods=["PUT"], response_model=Goals)



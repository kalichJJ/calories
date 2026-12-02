from fastapi import APIRouter
from app.core.config import settings
from app.modules.diary.days.application.use_cases import get_or_create_day, create_day, get_day
from app.modules.diary.days.presentation.schemas import DiaryDayResponse

router = APIRouter(prefix=f"{settings.api_prefix}/diary-days", tags=["diary"])

router.add_api_route("", get_or_create_day, methods=["GET"], response_model=DiaryDayResponse)
router.add_api_route("", create_day, methods=["POST"], response_model=DiaryDayResponse, status_code=201)
router.add_api_route("/{day_id}", get_day, methods=["GET"], response_model=DiaryDayResponse)



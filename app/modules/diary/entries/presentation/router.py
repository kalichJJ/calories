from fastapi import APIRouter
from app.core.config import settings
from app.modules.diary.entries.application.use_cases import create_entry, list_entries, patch_entry, delete_entry
from app.modules.diary.days.presentation.schemas import DiaryEntryResponse

router = APIRouter(prefix=f"{settings.api_prefix}", tags=["diary entries"])

router.add_api_route("/meals/{meal_id}/entries", create_entry, methods=["POST"], response_model=DiaryEntryResponse, status_code=201)
router.add_api_route("/meals/{meal_id}/entries", list_entries, methods=["GET"], response_model=list[DiaryEntryResponse])
router.add_api_route("/entries/{entry_id}", patch_entry, methods=["PATCH"], response_model=DiaryEntryResponse)
router.add_api_route("/entries/{entry_id}", delete_entry, methods=["DELETE"], status_code=204)



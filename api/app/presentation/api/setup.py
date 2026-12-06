# api/app/presentation/api/setup.py

"""Super-admin setup checklist for a new deployment."""

import uuid
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.application.services.setup_checklist_service import Checklist, SetupChecklistService
from app.presentation.api.dependencies import get_setup_checklist_service, require_super_admin

router = APIRouter()

ItemKey = Literal["public_addresses", "email", "bot_protection", "billing", "signups"]


class ChecklistItemResponse(BaseModel):
    key: str
    done: bool
    skipped: bool
    skippable: bool


class ChecklistResponse(BaseModel):
    items: List[ChecklistItemResponse]
    hidden: bool
    complete: bool

    @classmethod
    def from_domain(cls, c: Checklist) -> "ChecklistResponse":
        return cls(
            items=[ChecklistItemResponse(key=i.key, done=i.done, skipped=i.skipped, skippable=i.skippable) for i in c.items],
            hidden=c.hidden,
            complete=c.complete,
        )


class ChecklistUpdate(BaseModel):
    skip: Optional[ItemKey] = None
    unskip: Optional[ItemKey] = None
    hidden: Optional[bool] = None


@router.get("/checklist", response_model=ChecklistResponse)
async def get_setup_checklist(
    user: Dict[str, Any] = Depends(require_super_admin),
    service: SetupChecklistService = Depends(get_setup_checklist_service),
) -> ChecklistResponse:
    return ChecklistResponse.from_domain(await service.get())


@router.patch("/checklist", response_model=ChecklistResponse)
async def update_setup_checklist(
    body: ChecklistUpdate,
    user: Dict[str, Any] = Depends(require_super_admin),
    service: SetupChecklistService = Depends(get_setup_checklist_service),
) -> ChecklistResponse:
    """Skip or bring back an item, or hide the whole checklist."""
    return ChecklistResponse.from_domain(
        await service.update(uuid.UUID(str(user["id"])), body.skip, body.unskip, body.hidden)
    )

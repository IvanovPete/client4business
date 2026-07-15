from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# ─── Request / Response ──────────────────────────────────────────────
class CreateApprovalRequest(BaseModel):
    source_type: str = Field(...,
                             pattern=r"^(publication|scenario|edit|external)$")
    source_id: str
    title: str = Field(..., max_length=256)
    description: Optional[str] = None
    reviewer_user_ids: List[str] = Field(default_factory=list)


class ApprovalEventResponse(BaseModel):
    id: str
    action: str
    actor_user_id: str
    comment: Optional[str] = None
    old_status: Optional[str] = None
    new_status: str
    created_at: str  # ISO datetime string


class ApprovalRequestResponse(BaseModel):
    id: str
    workspace_id: str
    source_type: str
    source_id: str
    title: str
    description: Optional[str] = None
    status: str
    created_by: str
    created_at: str
    updated_at: str
    reviewer_user_ids: List[str] = Field(default_factory=list)
    events: List[ApprovalEventResponse] = Field(default_factory=list)


class ApprovalListResponse(BaseModel):
    items: List[ApprovalRequestResponse]
    total: int


# ─── Decision payloads ───────────────────────────────────────────────
class ApprovePayload(BaseModel):
    comment: str = "Approved"


class RejectPayload(BaseModel):
    reason: str


class CancelPayload(BaseModel):
    reason: str


# ─── Error ───────────────────────────────────────────────────────────
class ErrorResponse(BaseModel):
    detail: str

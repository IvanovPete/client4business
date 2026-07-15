from typing import Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status

from app.core.security import parse_auth_header, require_action, AuthContext
from app.models.schemas import (
    CreateApprovalRequest,
    ApprovalRequestResponse,
    ApprovalListResponse,
    ApprovePayload,
    RejectPayload,
    CancelPayload,
    ErrorResponse,
)
from app.services import approval_service as svc

router = APIRouter(prefix="/api/v1")


def _get_auth_ctx(x_auth_info: Optional[str] = Header(None)) -> AuthContext:
    return parse_auth_header(x_auth_info)


def _check_workspace(auth: AuthContext, workspace_id: str):
    if auth.workspace_id != "*" and auth.workspace_id != workspace_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Access to this workspace denied")


# ─── Create ──────────────────────────────────────────────────────────


@router.post(
    "/workspaces/{workspace_id}/approval-requests",
    response_model=ApprovalRequestResponse,
    status_code=status.HTTP_201_CREATED,
    responses={400: {"model": ErrorResponse}, 403: {"model": ErrorResponse}},
)
async def create_approval_request(
    workspace_id: str,
    payload: CreateApprovalRequest,
    auth: AuthContext = Depends(_get_auth_ctx),
):
    require_action("approval:create", auth)
    _check_workspace(auth, workspace_id)

    return await svc.create_approval_request(
        workspace_id=workspace_id,
        payload=payload,
        actor_user_id=auth.user_id,
    )


# ─── List ────────────────────────────────────────────────────────────


@router.get(
    "/workspaces/{workspace_id}/approval-requests",
    response_model=ApprovalListResponse,
    responses={403: {"model": ErrorResponse}},
)
async def list_approval_requests(
    workspace_id: str,
    status: Optional[str] = Query(
        None, pattern=r"^(pending|approved|rejected|cancelled)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    auth: AuthContext = Depends(_get_auth_ctx),
):
    require_action("approval:read", auth)
    _check_workspace(auth, workspace_id)

    return await svc.list_approval_requests(
        workspace_id=workspace_id,
        status=status,
        limit=limit,
        offset=offset,
    )


# ─── Get one ─────────────────────────────────────────────────────────


@router.get(
    "/workspaces/{workspace_id}/approval-requests/{request_id}",
    response_model=ApprovalRequestResponse,
    responses={403: {"model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
async def get_approval_request(
    workspace_id: str,
    request_id: str,
    auth: AuthContext = Depends(_get_auth_ctx),
):
    require_action("approval:read", auth)
    _check_workspace(auth, workspace_id)

    entity = await svc.get_approval_request(workspace_id, request_id)
    if entity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Approval request not found")

    return entity


# ─── Approve ─────────────────────────────────────────────────────────


@router.post(
    "/workspaces/{workspace_id}/approval-requests/{request_id}/approve",
    response_model=ApprovalRequestResponse,
    responses={400: {"model": ErrorResponse}, 403: {
        "model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
async def approve_approval_request(
    workspace_id: str,
    request_id: str,
    payload: ApprovePayload,
    auth: AuthContext = Depends(_get_auth_ctx),
):
    require_action("approval:decide", auth)
    _check_workspace(auth, workspace_id)

    try:
        entity = await svc.approve_request(
            workspace_id=workspace_id,
            request_id=request_id,
            actor_user_id=auth.user_id,
            comment=payload.comment,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if entity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Approval request not found")

    return entity


# ─── Reject ──────────────────────────────────────────────────────────


@router.post(
    "/workspaces/{workspace_id}/approval-requests/{request_id}/reject",
    response_model=ApprovalRequestResponse,
    responses={400: {"model": ErrorResponse}, 403: {
        "model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
async def reject_approval_request(
    workspace_id: str,
    request_id: str,
    payload: RejectPayload,
    auth: AuthContext = Depends(_get_auth_ctx),
):
    require_action("approval:decide", auth)
    _check_workspace(auth, workspace_id)

    try:
        entity = await svc.reject_request(
            workspace_id=workspace_id,
            request_id=request_id,
            actor_user_id=auth.user_id,
            reason=payload.reason,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if entity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Approval request not found")

    return entity


# ─── Cancel ──────────────────────────────────────────────────────────


@router.post(
    "/workspaces/{workspace_id}/approval-requests/{request_id}/cancel",
    response_model=ApprovalRequestResponse,
    responses={400: {"model": ErrorResponse}, 403: {
        "model": ErrorResponse}, 404: {"model": ErrorResponse}},
)
async def cancel_approval_request(
    workspace_id: str,
    request_id: str,
    payload: CancelPayload,
    auth: AuthContext = Depends(_get_auth_ctx),
):
    require_action("approval:cancel", auth)
    _check_workspace(auth, workspace_id)

    try:
        entity = await svc.cancel_request(
            workspace_id=workspace_id,
            request_id=request_id,
            actor_user_id=auth.user_id,
            reason=payload.reason,
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    if entity is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Approval request not found")

    return entity

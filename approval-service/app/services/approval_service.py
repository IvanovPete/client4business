import json
from datetime import datetime, timezone
from typing import List, Optional
from uuid import uuid4

import aiosqlite

from app.db.database import get_db
from app.models import db_models as st
from app.models.schemas import (
    CreateApprovalRequest,
    ApprovalRequestResponse,
    ApprovalListResponse,
    ApprovalEventResponse,
)


async def create_approval_request(
    workspace_id: str,
    payload: CreateApprovalRequest,
    actor_user_id: str,
) -> ApprovalRequestResponse:
    """Создать заявку на согласование."""
    req_id = str(uuid4())
    evt_id = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    reviewer_ids_json = json.dumps(payload.reviewer_user_ids)

    db = await get_db()
    try:
        await db.execute(
            """INSERT INTO approval_requests
               (id, workspace_id, source_type, source_id, title, description,
                status, created_by, created_at, updated_at, reviewer_user_ids)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (req_id, workspace_id, payload.source_type, payload.source_id,
             payload.title, payload.description,
             st.PENDING, actor_user_id, now, now, reviewer_ids_json),
        )
        await db.execute(
            """INSERT INTO approval_events
               (id, request_id, action, actor_user_id, comment,
                old_status, new_status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (evt_id, req_id, "create", actor_user_id, None,
             None, st.PENDING, now),
        )
        await db.commit()
    finally:
        await db.close()

    return await get_approval_request(workspace_id, req_id)


async def get_approval_request(
    workspace_id: str,
    request_id: str,
) -> Optional[ApprovalRequestResponse]:
    """Получить одну заявку (с проверкой workspace)."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT * FROM approval_requests WHERE id = ? AND workspace_id = ?",
            (request_id, workspace_id),
        )
        row = await cursor.fetchone()
        if row is None:
            return None

        req = dict(row)

        cursor2 = await db.execute(
            "SELECT * FROM approval_events WHERE request_id = ? ORDER BY created_at",
            (request_id,),
        )
        events = [dict(e) for e in await cursor2.fetchall()]

        return _build_response(req, events)
    finally:
        await db.close()


async def list_approval_requests(
    workspace_id: str,
    status: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> ApprovalListResponse:
    """Получить список заявок в workspace."""
    db = await get_db()
    try:
        where = "WHERE workspace_id = ?"
        params: list = [workspace_id]

        if status:
            where += " AND status = ?"
            params.append(status)

        cursor = await db.execute(
            f"SELECT COUNT(*) FROM approval_requests {where}", params
        )
        total = (await cursor.fetchone())[0]

        cursor = await db.execute(
            f"SELECT * FROM approval_requests {where} ORDER BY created_at DESC LIMIT ? OFFSET ?",
            params + [limit, offset],
        )
        rows = await cursor.fetchall()

        items = []
        for row in rows:
            r = dict(row)
            items.append(ApprovalRequestResponse(
                id=r["id"],
                workspace_id=r["workspace_id"],
                source_type=r["source_type"],
                source_id=r["source_id"],
                title=r["title"],
                description=r["description"],
                status=r["status"],
                created_by=r["created_by"],
                created_at=r["created_at"],
                updated_at=r["updated_at"],
                reviewer_user_ids=json.loads(r["reviewer_user_ids"]),
                events=[],
            ))

        return ApprovalListResponse(items=items, total=total)
    finally:
        await db.close()


async def approve_request(
    workspace_id: str,
    request_id: str,
    actor_user_id: str,
    comment: str = "Approved",
) -> Optional[ApprovalRequestResponse]:
    return await _change_status(workspace_id, request_id, actor_user_id,
                                new_status=st.APPROVED, action="approve", comment=comment)


async def reject_request(
    workspace_id: str,
    request_id: str,
    actor_user_id: str,
    reason: str,
) -> Optional[ApprovalRequestResponse]:
    return await _change_status(workspace_id, request_id, actor_user_id,
                                new_status=st.REJECTED, action="reject", comment=reason)


async def cancel_request(
    workspace_id: str,
    request_id: str,
    actor_user_id: str,
    reason: str,
) -> Optional[ApprovalRequestResponse]:
    return await _change_status(workspace_id, request_id, actor_user_id,
                                new_status=st.CANCELLED, action="cancel", comment=reason)


async def _change_status(
    workspace_id: str,
    request_id: str,
    actor_user_id: str,
    new_status: str,
    action: str,
    comment: Optional[str] = None,
) -> Optional[ApprovalRequestResponse]:
    """Общий метод для изменения статуса заявки."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "SELECT status, workspace_id FROM approval_requests WHERE id = ?",
            (request_id,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None

        old_status = row["status"]
        ws_id = row["workspace_id"]

        if ws_id != workspace_id:
            return None

        if old_status in st.FINAL_STATUSES:
            raise ValueError(
                f"Cannot {action} request in final status '{old_status}'"
            )
        if action == "cancel" and old_status != st.PENDING:
            raise ValueError(
                f"Cannot cancel request in status '{old_status}'; only pending requests can be cancelled"
            )

        now = datetime.now(timezone.utc).isoformat()
        evt_id = str(uuid4())

        await db.execute(
            "UPDATE approval_requests SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, now, request_id),
        )
        await db.execute(
            """INSERT INTO approval_events
               (id, request_id, action, actor_user_id, comment, old_status, new_status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (evt_id, request_id, action, actor_user_id,
             comment, old_status, new_status, now),
        )
        await db.commit()
    finally:
        await db.close()

    return await get_approval_request(workspace_id, request_id)


# ─── Helpers ─────────────────────────────────────────────────────────

def _build_response(req: dict, events: List[dict]) -> ApprovalRequestResponse:
    return ApprovalRequestResponse(
        id=req["id"],
        workspace_id=req["workspace_id"],
        source_type=req["source_type"],
        source_id=req["source_id"],
        title=req["title"],
        description=req["description"],
        status=req["status"],
        created_by=req["created_by"],
        created_at=req["created_at"],
        updated_at=req["updated_at"],
        reviewer_user_ids=json.loads(req["reviewer_user_ids"]),
        events=[
            ApprovalEventResponse(
                id=e["id"],
                action=e["action"],
                actor_user_id=e["actor_user_id"],
                comment=e["comment"],
                old_status=e["old_status"],
                new_status=e["new_status"],
                created_at=e["created_at"],
            )
            for e in events
        ],
    )

"""
Интеграционные тесты для approval-service.
"""

import json
import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

BASE = "/api/v1"

AUTH_HEADER = json.dumps({
    "user_id": "usr_test",
    "workspace_id": "ws_1",
    "actions": ["approval:create", "approval:read", "approval:decide", "approval:cancel"],
})

AUTH_HEADER_WS2 = json.dumps({
    "user_id": "usr_test",
    "workspace_id": "ws_2",
    "actions": ["approval:create", "approval:read", "approval:decide", "approval:cancel"],
})

NO_READ_HEADER = json.dumps({
    "user_id": "usr_no_read",
    "workspace_id": "ws_1",
    "actions": ["approval:create", "approval:decide"],
})


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ─── Health ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_ready(client):
    resp = await client.get("/ready")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ready"}


# ─── CRUD ────────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_create_and_get(client):
    payload = {
        "source_type": "publication",
        "source_id": "pub_123",
        "title": "Instagram reel draft",
        "description": "Needs final approval",
        "reviewer_user_ids": ["usr_1", "usr_2"],
    }
    resp = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests",
        json=payload,
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["workspace_id"] == "ws_1"
    assert data["source_type"] == "publication"
    assert data["title"] == "Instagram reel draft"
    assert data["status"] == "pending"
    assert data["created_by"] == "usr_test"
    assert data["reviewer_user_ids"] == ["usr_1", "usr_2"]
    assert len(data["events"]) == 1
    assert data["events"][0]["action"] == "create"

    # GET
    rid = data["id"]
    resp2 = await client.get(
        f"{BASE}/workspaces/ws_1/approval-requests/{rid}",
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    assert resp2.status_code == 200
    assert resp2.json()["id"] == rid


@pytest.mark.asyncio
async def test_create_no_auth(client):
    resp = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests",
        json={"source_type": "publication",
              "source_id": "pub_1", "title": "Test"},
    )
    # no auth header → default admin (if auth disabled), so should work
    assert resp.status_code == 201


@pytest.mark.asyncio
async def test_list(client):
    # Создаём 3 заявки
    for i in range(3):
        await client.post(
            f"{BASE}/workspaces/ws_1/approval-requests",
            json={"source_type": "publication",
                  "source_id": f"pub_{i}", "title": f"Test {i}"},
            headers={"X-Auth-Info": AUTH_HEADER},
        )

    resp = await client.get(
        f"{BASE}/workspaces/ws_1/approval-requests",
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] >= 3
    assert len(data["items"]) >= 3


@pytest.mark.asyncio
async def test_workspace_isolation(client):
    # Создаём в ws_1
    resp = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests",
        json={"source_type": "publication",
              "source_id": "pub_ws1", "title": "WS1"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    assert resp.status_code == 201
    rid = resp.json()["id"]

    # Пытаемся прочитать из ws_2 → 404 (не найдено)
    resp2 = await client.get(
        f"{BASE}/workspaces/ws_2/approval-requests/{rid}",
        headers={"X-Auth-Info": AUTH_HEADER_WS2},
    )
    assert resp2.status_code == 404


@pytest.mark.asyncio
async def test_approve(client):
    resp = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests",
        json={"source_type": "publication",
              "source_id": "pub_approve", "title": "Approve test"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    rid = resp.json()["id"]

    resp2 = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests/{rid}/approve",
        json={"comment": "Looks good"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "approved"
    assert len(resp2.json()["events"]) == 2


@pytest.mark.asyncio
async def test_reject(client):
    resp = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests",
        json={"source_type": "edit",
              "source_id": "edit_1", "title": "Reject test"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    rid = resp.json()["id"]

    resp2 = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests/{rid}/reject",
        json={"reason": "Brand tone is wrong"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "rejected"


@pytest.mark.asyncio
async def test_cancel(client):
    resp = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests",
        json={"source_type": "scenario",
              "source_id": "sc_1", "title": "Cancel test"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    rid = resp.json()["id"]

    resp2 = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests/{rid}/cancel",
        json={"reason": "Draft was removed"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "cancelled"


@pytest.mark.asyncio
async def test_cannot_approve_twice(client):
    resp = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests",
        json={"source_type": "publication",
              "source_id": "pub_double", "title": "Double test"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    rid = resp.json()["id"]

    # Первый approve — OK
    r1 = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests/{rid}/approve",
        json={"comment": "OK"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    assert r1.status_code == 200

    # Второй — 400 (финальное состояние)
    r2 = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests/{rid}/approve",
        json={"comment": "Again"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    assert r2.status_code == 400


@pytest.mark.asyncio
async def test_cannot_cancel_approved(client):
    resp = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests",
        json={"source_type": "publication",
              "source_id": "pub_cancel_apr", "title": "Cancel approved test"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    rid = resp.json()["id"]

    # Approve
    await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests/{rid}/approve",
        json={"comment": "OK"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )

    # Cancel — 400
    r2 = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests/{rid}/cancel",
        json={"reason": "Just because"},
        headers={"X-Auth-Info": AUTH_HEADER},
    )
    assert r2.status_code == 400


@pytest.mark.asyncio
async def test_forbidden_no_action(client):
    resp = await client.post(
        f"{BASE}/workspaces/ws_1/approval-requests",
        json={"source_type": "publication",
              "source_id": "pub_no_read", "title": "No read test"},
        headers={"X-Auth-Info": NO_READ_HEADER},
    )
    # create разрешён
    assert resp.status_code == 201
    rid = resp.json()["id"]

    # read запрещён
    resp2 = await client.get(
        f"{BASE}/workspaces/ws_1/approval-requests/{rid}",
        headers={"X-Auth-Info": NO_READ_HEADER},
    )
    assert resp2.status_code == 403

"""
Auth stub.

For local development the service accepts an X-Auth-Info header with a JSON body:

    {
      "user_id": "usr_1",
      "workspace_id": "ws_1",
      "actions": ["approval:create", "approval:read", "approval:decide", "approval:cancel"]
    }

Actions:
  - approval:read    — чтение заявок
  - approval:create  — создание заявки
  - approval:decide  — approve / reject
  - approval:cancel  — cancel

If auth is disabled (auth_enabled=False) the stub uses a default admin
context so endpoints work without the header.
"""

from dataclasses import dataclass, field
from typing import List

from fastapi import Header, HTTPException, status

from app.core.config import settings


@dataclass
class AuthContext:
    user_id: str
    workspace_id: str
    actions: List[str] = field(default_factory=list)


_DEFAULT_CTX = AuthContext(
    user_id="sys_admin",
    workspace_id="*",
    actions=["approval:create", "approval:read", "approval:decide", "approval:cancel"],
)


def parse_auth_header(x_auth_info: str | None = None) -> AuthContext:
    """Parse the X-Auth-Info header (JSON). Falls back to default stub context."""
    import json

    if not x_auth_info:
        if not settings.auth_enabled:
            return _DEFAULT_CTX
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing X-Auth-Info header")

    try:
        data = json.loads(x_auth_info)
    except json.JSONDecodeError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid X-Auth-Info header format (expect JSON)")

    user_id = data.get("user_id")
    workspace_id = data.get("workspace_id")
    actions = data.get("actions", [])

    if not user_id or not workspace_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="user_id and workspace_id are required")

    return AuthContext(user_id=user_id, workspace_id=workspace_id, actions=actions)


def require_action(action: str, ctx: AuthContext) -> None:
    """Check that the auth context includes the specified action."""
    if action not in ctx.actions:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Action '{action}' is not allowed")

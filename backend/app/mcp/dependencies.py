"""Shared helpers for the MCP package.

The session maker and the login-token check live here so server.py
and tools.py do not repeat them.
"""

import contextvars
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import SessionLocal
from app.modules.chat import tools
from app.modules.users import repositories as user_repositories
from app.modules.users.models import User

# The user behind the current MCP request, set by the auth middleware
# in server.py. Stdio use has no request and leaves this empty — the
# tools then run unfiltered, as a local trusted client.
current_mcp_user_id: contextvars.ContextVar[uuid.UUID | None] = (
    contextvars.ContextVar("current_mcp_user_id", default=None)
)


@asynccontextmanager
async def get_mcp_session() -> AsyncGenerator[AsyncSession]:
    async with SessionLocal() as session:
        yield session


async def run_tool(name: str, args: dict[str, Any]) -> dict:
    """Run one chat tool by name, the same way the chat endpoint does —
    filtered to the areas of the user whose token made the request."""
    async with get_mcp_session() as session:
        viewer = None
        user_id = current_mcp_user_id.get()
        if user_id is not None:
            viewer = await user_repositories.get_user_by_id(session, user_id)
        return await tools.execute_tool(session, name, args, viewer=viewer)


async def authenticate_token(token: str) -> User | None:
    """Resolve a login token to its user, or None. A token counts only
    if it decodes, its version still matches the account's, and its
    user still exists and is active — the same rules as the REST API."""
    if not token:
        return None
    payload = decode_access_token(token)
    if payload is None:
        return None
    try:
        user_id = uuid.UUID(payload.get("sub"))
    except (ValueError, TypeError, AttributeError):
        return None
    async with get_mcp_session() as session:
        user = await user_repositories.get_user_by_id(session, user_id)
    if user is None or not user.is_active:
        return None
    if int(payload.get("ver") or 0) != user.token_version:
        return None
    return user

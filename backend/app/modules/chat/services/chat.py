import time
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import TooManyRequestsError
from app.integrations.llm import client
from app.modules.chat import tools
from app.modules.chat.prompts import SYSTEM_PROMPT
from app.modules.chat.schemas import ChatRequest, ChatResponse
from app.modules.users.models import User

# Per-user chat limit: at most 10 requests in any rolling minute.
# In-process on purpose — the service runs as a single instance.
_RATE_LIMIT = 10
_RATE_WINDOW = 60.0
_hits: dict[str, list[float]] = {}


def _check_rate_limit(user_id) -> None:
    now = time.monotonic()
    key = str(user_id)
    recent = [t for t in _hits.get(key, []) if now - t < _RATE_WINDOW]
    if len(recent) >= _RATE_LIMIT:
        raise TooManyRequestsError(
            "You are sending chat messages too quickly. "
            "Please wait a moment."
        )
    recent.append(now)
    _hits[key] = recent


async def get_reply(
    session: AsyncSession, data: ChatRequest, current_user: User
) -> ChatResponse:
    _check_rate_limit(current_user.id)

    async def run_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
        return await tools.execute_tool(
            session, name, args, viewer=current_user
        )

    reply = await client.generate_reply(
        SYSTEM_PROMPT,
        data.messages,
        tool_declarations=tools.TOOL_DECLARATIONS,
        tool_runner=run_tool,
    )
    return ChatResponse(reply=reply)

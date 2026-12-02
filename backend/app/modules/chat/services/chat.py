from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.rate_limit import RateLimiter
from app.integrations.llm import client
from app.modules.chat import tools
from app.modules.chat.prompts import SYSTEM_PROMPT
from app.modules.chat.schemas import ChatRequest, ChatResponse
from app.modules.users.models import User

# Per-user chat limit: at most 10 requests in any rolling minute.
chat_limiter = RateLimiter(
    10,
    60.0,
    "You are sending chat messages too quickly. Please wait a moment.",
)


async def get_reply(
    session: AsyncSession, data: ChatRequest, current_user: User
) -> ChatResponse:
    chat_limiter.hit(str(current_user.id))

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

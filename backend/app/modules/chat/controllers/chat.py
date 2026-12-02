from fastapi import APIRouter

from app.modules.chat import services
from app.modules.chat.schemas import ChatRequest, ChatResponse
from app.modules.chat.dependencies import SessionDep, CurrentUser

chat_router = APIRouter(prefix="/chat", tags=["chat"])


@chat_router.post("", response_model=ChatResponse)
async def chat(
    data: ChatRequest, session: SessionDep, current_user: CurrentUser
) -> ChatResponse:
    return await services.get_reply(session, data, current_user)

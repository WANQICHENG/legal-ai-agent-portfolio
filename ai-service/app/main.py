from fastapi import FastAPI

from app.api import (
    agent_chat,
    agent_debug,
    agent_skill,
    chat,
    conversation_runtime,
    document,
    health,
    rag_chat,
    rag_debug,
)
from app.core.config import get_settings
from app.core.security import InternalServiceAuthMiddleware
from app.api.review_types import router as review_types_router

settings = get_settings()

app = FastAPI(title=settings.app_name)
app.add_middleware(InternalServiceAuthMiddleware)
app.include_router(health.router)
app.include_router(chat.router)
app.include_router(document.router)
app.include_router(rag_chat.router)
app.include_router(rag_debug.router)
app.include_router(agent_chat.router)
app.include_router(agent_debug.router)
app.include_router(agent_skill.router)
app.include_router(conversation_runtime.router)
app.include_router(review_types_router)

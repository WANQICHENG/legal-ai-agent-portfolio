"""Authentication boundary for requests coming from the Spring Boot service."""

from __future__ import annotations

import secrets

from fastapi import HTTPException, Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response

from app.core.config import get_settings

SERVICE_TOKEN_HEADER = "X-Service-Token"
USER_ID_HEADER = "X-User-Id"
PUBLIC_PATHS = {"/health", "/docs", "/redoc", "/openapi.json"}


class InternalServiceAuthMiddleware(BaseHTTPMiddleware):
    """Reject non-public requests that are not authenticated internal calls."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        if request.url.path in PUBLIC_PATHS:
            return await call_next(request)

        expected = get_settings().service_token
        provided = request.headers.get(SERVICE_TOKEN_HEADER, "")
        if not provided or not secrets.compare_digest(provided, expected):
            return JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"detail": "Unauthorized"},
            )
        return await call_next(request)


def get_internal_user_id(request: Request) -> str:
    """Read the trusted user identity injected by the authenticated backend."""

    user_id = request.headers.get(USER_ID_HEADER, "").strip()
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing internal user identity",
        )
    if len(user_id) > 128:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid internal user identity",
        )
    return user_id

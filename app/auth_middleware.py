from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.auth import verify_access_token
from app.errors import ApiError


_PUBLIC_PREFIXES = ("/auth", "/docs", "/redoc", "/openapi.json")


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path
        if any(path.startswith(p) for p in _PUBLIC_PREFIXES):
            return await call_next(request)
        auth = request.headers.get("Authorization")
        if not auth or not auth.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"error_code": "TOKEN_INVALID", "message": "Токен отсутствует или невалиден", "details": None},
            )
        token = auth[7:].strip().replace("\r", "").replace("\n", "")
        try:
            payload = verify_access_token(token)
        except ApiError as e:
            return JSONResponse(status_code=e.status_code, content={"error_code": e.error_code, "message": e.message, "details": e.details})
        request.state.user_id = payload["sub"]
        return await call_next(request)

import json
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Tuple

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = logging.getLogger(__name__)

MUTATING_METHODS = {"POST", "PUT", "DELETE"}


def _mask_sensitive(data: Any) -> Any:
    return {k: "***" if "password" in k.lower() else v for k, v in data.items()}


def _body_for_log(body_bytes: bytes) -> Any:
    if not body_bytes:
        return None
    try:
        data = json.loads(body_bytes.decode("utf-8"))
        return _mask_sensitive(data)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return "JSON некорректен"


async def _read_and_replay_body(request: Request) -> Tuple[Request, bytes]:
    body = await request.body()

    async def receive():
        return {"type": "http.request", "body": body}

    return Request(request.scope, receive), body


class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = str(uuid.uuid4())
        timestamp = datetime.now(timezone.utc).isoformat()
        start = time.perf_counter()
        method, endpoint = request.method, request.url.path

        if method in MUTATING_METHODS:
            request, body_bytes = await _read_and_replay_body(request)
            body_for_log = _body_for_log(body_bytes)
        else:
            body_for_log = None

        try:
            response = await call_next(request)
            status_code = response.status_code
        except Exception as exc:
            logger.exception(f"Unhandled exception: {exc}")
            response = JSONResponse(status_code=500, content={"detail": "Internal Server Error"})
            status_code = 500

        log_entry = {
            "request_id": request_id,
            "method": method,
            "endpoint": endpoint,
            "status_code": status_code,
            "duration_ms": round((time.perf_counter() - start) * 1000, 2),
            "user_id": getattr(request.state, "user_id", None),
            "timestamp": timestamp,
        }
        if body_for_log is not None:
            log_entry["request_body"] = body_for_log

        response.headers["X-Request-Id"] = request_id
        logger.info(json.dumps(log_entry, ensure_ascii=False))
        return response

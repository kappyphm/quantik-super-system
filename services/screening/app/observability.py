"""Structured logging, request context, CORS and rate limiting.

Installed on every service app via install(app, settings). Logs go to
stdout as one JSON object per line so container log collectors can parse
them. Rate limiting is a per-client-IP fixed window held in memory; the
gateway is the public edge, this is a backstop inside each service.
"""
from __future__ import annotations

import json
import logging
import sys
import threading
import time
import uuid
from contextvars import ContextVar

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

request_id_ctx: ContextVar[str] = ContextVar("request_id", default="-")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": request_id_ctx.get(),
        }
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


def configure_logging(service: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    logging.getLogger("uvicorn.access").disabled = True
    logging.getLogger(service).info("logging configured service=%s", service)


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        token = request_id_ctx.set(rid)
        start = time.monotonic()
        try:
            response = await call_next(request)
        finally:
            request_id_ctx.reset(token)
        duration_ms = int((time.monotonic() - start) * 1000)
        response.headers["x-request-id"] = rid
        logging.getLogger("http").info(
            "%s %s -> %s %dms",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, per_minute: int = 300):
        super().__init__(app)
        self.per_minute = max(per_minute, 1)
        self._lock = threading.Lock()
        self._buckets: dict[str, tuple[int, float]] = {}

    async def dispatch(self, request: Request, call_next):
        if request.url.path.startswith("/health"):
            return await call_next(request)
        client = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with self._lock:
            count, window_start = self._buckets.get(client, (0, now))
            if now - window_start >= 60:
                count, window_start = 0, now
            count += 1
            self._buckets[client] = (count, window_start)
            over = count > self.per_minute
        if over:
            return JSONResponse(
                status_code=429,
                content={"code": "RATE_LIMITED", "detail": "too many requests"},
                headers={"retry-after": "60"},
            )
        return await call_next(request)


def install(app: FastAPI, settings, service: str) -> None:
    configure_logging(service)
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(RateLimitMiddleware, per_minute=settings.rate_limit_per_minute)
    app.add_middleware(RequestContextMiddleware)

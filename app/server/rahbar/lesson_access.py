"""Enforce browser sign-in for private media, tutoring and playback sockets."""

import asyncio
from contextlib import suppress
from contextvars import ContextVar
from uuid import NAMESPACE_URL, uuid5

from fastapi import HTTPException
from starlette.requests import HTTPConnection
from starlette.responses import JSONResponse

learner = ContextVar("lesson_learner", default="")


def session_principal(session_id: str, account: str) -> str:
    # Each restart needs a fresh cursor. Bind its synthetic principal to its owner.
    subject = f"{account}:{session_id}" if account else session_id
    return str(uuid5(NAMESPACE_URL, "rahbar:web-demo:" + subject))


class LessonAccess:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        socket = scope["type"] == "websocket"
        if (not socket and scope["type"] != "http") or not scope["path"].startswith("/dev/"):
            return await self.app(scope, receive, send)
        connection = HTTPConnection(scope)
        try:
            config = getattr(connection.app.state, "lesson_auth", None)
            if config is None:
                raise HTTPException(401, "Sign in required")
            origin, authenticate = config
            if (socket or scope["method"] != "GET") and connection.headers.get("origin") != origin:
                raise HTTPException(403, "Invalid origin")
            account = (await asyncio.to_thread(authenticate, connection)).account_id
        except Exception as exc:
            if socket:
                return await send({"type": "websocket.close", "code": 1008})
            status = exc.status_code if isinstance(exc, HTTPException) else 503
            detail = exc.detail if isinstance(exc, HTTPException) else "Session check failed"
            return await JSONResponse({"detail": detail}, status, headers={"Cache-Control": "no-store"})(
                scope, receive, send)

        async def monitor():
            while True:
                await asyncio.sleep(20)
                try:
                    if (await asyncio.to_thread(authenticate, connection)).account_id == account:
                        continue
                except Exception:
                    pass
                await send({"type": "websocket.close", "code": 1008})
                return

        token = learner.set(account)
        watcher = asyncio.create_task(monitor()) if socket else None
        try:
            await self.app(scope, receive, send)
        finally:
            learner.reset(token)
            if watcher:
                watcher.cancel()
                with suppress(asyncio.CancelledError, RuntimeError):
                    await watcher

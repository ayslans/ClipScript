from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import auth
from app.api.routes import router
from app.core.config import ROOT
from app.core.errors import UserError
from app.services.auto_week import AutoWeek, is_enabled
from app.services.job_queue import JobQueue


def create_app(root: Path = ROOT) -> FastAPI:
    queue = JobQueue(root)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        queue.resume()
        auto_week = AutoWeek(queue)
        if is_enabled():
            auto_week.start()
        yield
        auto_week.stop()
        queue.shutdown()

    app = FastAPI(title="ClipScript", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.credentials = auth.load_credentials()
    app.state.queue = queue
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "api"])
    app.include_router(auth.router)
    app.include_router(router, dependencies=[Depends(auth.require_token)])

    @app.exception_handler(UserError)
    async def show_user_error(_: Request, error: UserError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=409)

    return app


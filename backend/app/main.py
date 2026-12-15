from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from urllib.parse import urlparse

from fastapi import Depends, FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.modules.auth.router import require_owner
from app.modules.auth.router import router as auth_router
from app.modules.channel.router import router as channel_router
from app.modules.connections.router import router as connections_router
from app.modules.costs.router import router as costs_router
from app.modules.licenses.router import router as licenses_router
from app.modules.looks.router import router as looks_router
from app.modules.notifications.router import router as notifications_router
from app.modules.profile.router import router as profile_router
from app.modules.schedule.router import router as schedule_router
from app.modules.series.router import router as series_router
from app.modules.settings.router import router as settings_router
from app.modules.system.router import router as system_router
from app.modules.videos.router import router as videos_router
from app.modules.voices.router import router as voices_router
from app.shared.config import get_config
from app.shared.db import migrate
from app.shared.errors import NotFound, RuleViolation, StepFailed

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
    "frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    migrate()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Offcam Studio", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    # Blocks other websites from reaching the local server through a DNS trick.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.middleware("http")
    async def guard(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        origin = request.headers.get("origin")
        if (
            request.method not in ("GET", "HEAD")
            and origin
            and urlparse(origin).netloc != request.headers.get("host")
        ):
            return JSONResponse({"detail": "Request came from another site"}, status_code=403)
        response = await call_next(request)
        response.headers.update(SECURITY_HEADERS)
        return response

    for error, status in ((RuleViolation, 409), (NotFound, 404), (StepFailed, 502)):
        app.add_exception_handler(error, _message(status))

    app.include_router(auth_router, prefix="/api")
    owner_only = [Depends(require_owner)]
    for router in (
        videos_router, schedule_router, connections_router, settings_router,
        profile_router, notifications_router, system_router,
        series_router, looks_router, voices_router, licenses_router, costs_router, channel_router,
    ):  # fmt: skip
        app.include_router(router, prefix="/api", dependencies=owner_only)

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str) -> Response:
        """Serves the built UI. Unknown paths get index.html so page reloads work."""
        root = get_config().static_dir.resolve()
        file = (root / path).resolve()
        if path.startswith("api/") or not root.is_dir():
            return JSONResponse({"detail": "Not found"}, status_code=404)
        if file.is_file() and file.is_relative_to(root):
            return FileResponse(file)
        return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})

    return app


def _message(status: int) -> Callable[[Request, Exception], Response]:
    return lambda _, error: JSONResponse({"detail": str(error)}, status_code=status)


app = create_app()

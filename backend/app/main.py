"""TransitHub pilot demo API (v0.2) - FastAPI application entry point.

Run from ``backend/``::

    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000

The DB lives at ``backend/data/transithub.db`` (override with ``TH_DB_PATH``,
recreate with ``TH_RESET=1``). Staff auth uses bearer sessions:
admin code from ``TH_ADMIN_CODE`` (or generated into ``<db dir>/admin-code.txt``),
operator company access codes and 6-digit driver codes. If ``frontend/dist``
exists it is served at ``/`` with SPA fallback; otherwise only the API is served.
"""
from __future__ import annotations

import asyncio
import contextlib
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__, admin, auth, driver, network, operator, passes, public, wallet
from .auth import LoginThrottle, bootstrap_admin_code
from .core import ApiError, iso, utcnow
from .db import get_db_path, init_db
from .sim import simulation_ticker

# frontend/dist sits next to backend/ in the repo. Resolved at call time so tests
# (and late frontend builds) can swap it without restarting the module.
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def _cors_origins() -> list[str]:
    raw = os.environ.get("TH_CORS_ORIGINS", "").strip()
    if not raw:
        return ["*"]
    origins = [part.strip() for part in raw.split(",") if part.strip()]
    return origins or ["*"]


@asynccontextmanager
async def lifespan(app: FastAPI):
    db_path = get_db_path()
    reset = os.environ.get("TH_RESET", "").strip().lower() in ("1", "true", "yes")
    init_db(db_path, reset=reset)
    app.state.db_path = db_path
    # Admin code: TH_ADMIN_CODE env, else generated 12-char code saved + printed to stderr.
    app.state.admin_code = bootstrap_admin_code(db_path)
    # Fresh failed-login counters per process start (see auth.LoginThrottle).
    app.state.login_throttle = LoginThrottle()
    task = asyncio.create_task(simulation_ticker(db_path), name="transithub-simulation")
    app.state.sim_task = task
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await task


app = FastAPI(
    title="TransitHub API",
    description=(
        "Pilot demo API for the TransitHub bus app (v0.2, Limpopo launch). "
        "Fictional operators, drivers and ads; simulated buses; demo credits only."
    ),
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

# API routers (all under /api). Order matters: these are matched before the SPA fallback.
app.include_router(public.router)
app.include_router(auth.router)
app.include_router(wallet.router)
app.include_router(passes.router)
app.include_router(driver.router)
app.include_router(operator.router)
app.include_router(network.router)
app.include_router(admin.router)


# --------------------------------------------------------------------------- #
# Error handling: every error is {"error": {"code", "message"}}
# --------------------------------------------------------------------------- #
def _error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@app.exception_handler(ApiError)
async def api_error_handler(request: Request, exc: ApiError) -> JSONResponse:
    response = _error_response(exc.status, exc.code, exc.message)
    for name, value in (exc.headers or {}).items():
        response.headers[name] = value
    return response


@app.exception_handler(RequestValidationError)
async def request_validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return _error_response(
        400,
        "VALIDATION",
        "The request body isn't valid. Check the fields and try again.",
    )


_HTTP_CODES = {
    400: "VALIDATION",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    422: "VALIDATION",
    429: "TOO_MANY_REQUESTS",
}


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    detail = exc.detail
    message = detail if isinstance(detail, str) else "Request failed."
    code = _HTTP_CODES.get(exc.status_code, "HTTP_ERROR")
    return _error_response(exc.status_code, code, message)


@app.get("/api", include_in_schema=False)
def api_root():
    return {
        "service": "transithub-api",
        "version": __version__,
        "time": iso(utcnow()),
        "docs": "/docs",
    }


# --------------------------------------------------------------------------- #
# Static SPA serving (optional; only if frontend/dist exists)
# --------------------------------------------------------------------------- #
@app.get("/{full_path:path}", include_in_schema=False)
async def serve_frontend(full_path: str):
    """Serve built SPA files, falling back to index.html for client-side routes."""
    if full_path == "api" or full_path.startswith("api/"):
        raise ApiError(404, "NOT_FOUND", "We couldn't find that API endpoint.")

    dist = Path(FRONTEND_DIST)
    index = dist / "index.html"
    if not index.is_file():
        raise ApiError(404, "NOT_FOUND", "Not found. The frontend build isn't available yet.")

    if full_path:
        dist_resolved = dist.resolve()
        try:
            candidate = (dist_resolved / full_path).resolve()
            candidate.relative_to(dist_resolved)
        except (ValueError, OSError):
            raise ApiError(404, "NOT_FOUND", "Not found.")
        if candidate.is_file():
            return FileResponse(candidate)
    # Unknown non-API GET path: let the SPA router handle it.
    return FileResponse(index)

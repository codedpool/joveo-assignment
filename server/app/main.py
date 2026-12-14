"""FastAPI application factory."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.api.security import RateLimiter, RunGate
from app.core.config import get_settings
from app.core.runtime import Runtime, build_runtime


def create_app(runtime: Runtime | None = None) -> FastAPI:
    def attach(app: FastAPI, rt: Runtime) -> None:
        app.state.runtime = rt
        app.state.limiter = RateLimiter(rt.settings.rate_limit_per_minute)
        app.state.run_limiter = RateLimiter(rt.settings.max_runs_per_client_per_hour, 3600.0)
        app.state.gate = RunGate(rt.settings.max_concurrent_runs)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if getattr(app.state, "runtime", None) is None:
            attach(app, build_runtime())
        yield

    app = FastAPI(title="Talent Market Scout", version="0.1.0", lifespan=lifespan)
    if runtime is not None:  # tests and embedders pass a ready runtime
        attach(app, runtime)
    origins = [
        o.strip().strip("\"'").rstrip("/")
        for o in get_settings().client_origin.split(",")
        if o.strip()
    ]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[*origins, "http://localhost:3000"],
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    app.include_router(router)

    @app.middleware("http")
    async def limit_body(request: Request, call_next):
        """Refuse oversized request bodies before they are parsed or sent to a model."""
        if request.method == "POST":
            limit = get_settings().max_body_bytes
            rt = getattr(request.app.state, "runtime", None)
            if rt is not None:
                limit = rt.settings.max_body_bytes
            size = request.headers.get("content-length")
            if size is None or not size.isdigit() or int(size) > limit:
                return JSONResponse(
                    status_code=413,
                    content={
                        "error": {"code": "too_large", "message": "Request body is too large."}
                    },
                )
        return await call_next(request)

    def envelope(status: int, code: str, message: str) -> JSONResponse:
        return JSONResponse(
            status_code=status, content={"error": {"code": code, "message": message}}
        )

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        return envelope(exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        where = ".".join(str(p) for p in first.get("loc", [])[1:])
        return envelope(422, "invalid_request", f"{where}: {first.get('msg', 'invalid input')}")

    return app


app = create_app()

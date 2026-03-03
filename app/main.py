"""
CivicBridge AI — Application Entry Point (Zero-Trust Security)
FastAPI app with JWT auth, RBAC, security middleware, PII masking, and Mangum handler.
"""
from __future__ import annotations

import logging
import os
import secrets

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, FileResponse

from app.api.routes import router
from app.auth.middleware import (
    ZeroTrustAuthMiddleware,
    generate_token_pair,
    rotate_refresh_token,
)
from app.auth.rbac import check_rbac
from app.security.middleware import (
    PIIMaskingFilter,
    SecurityMiddleware,
    RateLimiter,
)

# ---------------------------------------------------------------------------
# Logging — with PII masking
# ---------------------------------------------------------------------------

log_level = logging.DEBUG if os.environ.get("ENVIRONMENT") == "dev" else logging.INFO
logging.basicConfig(
    level=log_level,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
)
# Attach PII masking filter to root logger
for handler in logging.root.handlers:
    handler.addFilter(PIIMaskingFilter())

# ---------------------------------------------------------------------------
# FastAPI App
# ---------------------------------------------------------------------------

# Disable docs in production
_is_prod = os.environ.get("ENVIRONMENT") == "prod"

app = FastAPI(
    title="CivicBridge AI",
    description=(
        "AI-powered civic access platform that translates complex "
        "government policies into actionable workflows for Indian citizens."
    ),
    version="2.0.0-zero-trust",
    docs_url=None if _is_prod else "/docs",
    redoc_url=None if _is_prod else "/redoc",
)

# ---------------------------------------------------------------------------
# CORS — restricted
# ---------------------------------------------------------------------------

_allowed_origins = os.environ.get(
    "CORS_ORIGINS",
    "http://localhost:3000,http://localhost:8000,http://127.0.0.1:8000,http://localhost:5500,http://127.0.0.1:5500",
).split(",")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type", "Authorization", "X-API-Key", "X-Role", "X-Request-Nonce"],
)

# ---------------------------------------------------------------------------
# Security Middleware Stack (order matters: last added = outermost)
# Inner: SecurityMiddleware (rate limiting, request size, input sanitization)
# Outer: ZeroTrustAuthMiddleware (JWT validation, nonce replay, RBAC)
# ---------------------------------------------------------------------------

# ── Security Response Headers ──
class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Adds security response headers and request ID to every response."""
    async def dispatch(self, request: Request, call_next):
        # Generate request ID for tracing
        request_id = request.headers.get("X-Request-ID", secrets.token_hex(8))
        request.state.request_id = request_id

        response = await call_next(request)

        # Security headers
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), payment=()"
        )
        if _is_prod:
            response.headers["Strict-Transport-Security"] = (
                "max-age=63072000; includeSubDomains; preload"
            )
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self'; "
                "style-src 'self' https://fonts.googleapis.com; "
                "font-src 'self' https://fonts.gstatic.com; "
                "img-src 'self' data:; "
                "connect-src 'self'; "
                "frame-ancestors 'none'"
            )
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"

        return response

app.add_middleware(SecurityMiddleware, rate_limiter=RateLimiter())
app.add_middleware(ZeroTrustAuthMiddleware)
app.add_middleware(SecurityHeadersMiddleware)

# ---------------------------------------------------------------------------
# Global Exception Handlers — no stack trace leakage
# ---------------------------------------------------------------------------


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Return clean validation errors without internal details."""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error.get("loc", [])),
            "message": error.get("msg", "Invalid input"),
        })
    return JSONResponse(
        status_code=422,
        content={"detail": "Validation error", "errors": errors},
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all handler — never leak stack traces."""
    logging.error(f"Unhandled: {type(exc).__name__}")
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal error occurred. Please try again later."},
    )


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

app.include_router(router)


# ---------------------------------------------------------------------------
# Schemes endpoint (public data — useful for frontend)
# ---------------------------------------------------------------------------

@app.get("/api/schemes")
def list_schemes():
    """List all available government schemes (public metadata)."""
    from app.domain.eligibility_engine import load_schemes
    schemes = load_schemes()
    return [
        {
            "scheme_id": s.schemeId,
            "name": s.name,
            "description": s.description,
            "category": s.category.value,
            "criteria_count": len(s.eligibilityCriteria),
        }
        for s in schemes
    ]


# ---------------------------------------------------------------------------
# Auth endpoints (unauthenticated — public)
# ---------------------------------------------------------------------------

class TokenRequest(BaseModel):
    user_id: str
    role: str = "citizen"
    # In production, this would validate credentials (password, OTP, etc.)
    # For demo/MVP, we issue tokens based on user_id + role claim


class RefreshRequest(BaseModel):
    refresh_token: str


@app.post("/auth/token")
def auth_token(req: TokenRequest):
    """Issue a JWT access + refresh token pair."""
    if req.role not in {"citizen", "admin", "auditor"}:
        return JSONResponse(
            status_code=400,
            content={"detail": f"Invalid role: {req.role}"},
        )
    return generate_token_pair(req.user_id, req.role)


@app.post("/auth/refresh")
def auth_refresh(req: RefreshRequest):
    """Rotate refresh token and issue a new token pair."""
    result = rotate_refresh_token(req.refresh_token)
    if result is None:
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid or expired refresh token"},
        )
    return result


# ---------------------------------------------------------------------------
# Health check (unauthenticated)
# ---------------------------------------------------------------------------

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "CivicBridge AI",
        "version": "2.0.0-zero-trust",
        "security": "zero-trust-hardened",
    }


# ---------------------------------------------------------------------------
# Frontend — serve static files from /frontend
# ---------------------------------------------------------------------------

_frontend_dir = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "frontend"
)

if os.path.isdir(_frontend_dir):
    @app.get("/app")
    @app.get("/app/{path:path}")
    async def serve_frontend(path: str = "index.html"):
        """Serve the CivicBridge AI frontend SPA."""
        import pathlib
        file_path = pathlib.Path(_frontend_dir) / (path or "index.html")
        if file_path.suffix == "" or path == "":
            file_path = pathlib.Path(_frontend_dir) / "index.html"
        if file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(os.path.join(_frontend_dir, "index.html"))


# ---------------------------------------------------------------------------
# Mangum handler for AWS Lambda
# ---------------------------------------------------------------------------

try:
    from mangum import Mangum
    handler = Mangum(app)
except ImportError:
    handler = None

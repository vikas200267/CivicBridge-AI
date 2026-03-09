"""
CivicBridge AI — Application Entry Point (Zero-Trust Security)
FastAPI app with JWT auth, RBAC, security middleware, PII masking, and Mangum handler.
"""
from __future__ import annotations

import logging
import os
import secrets

from contextlib import asynccontextmanager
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
from app.middleware.performance import PerformanceMiddleware, CompressionMiddleware
from app.infrastructure.throttle import get_rate_limiter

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

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# AI Infrastructure (lazy initialization)
# ---------------------------------------------------------------------------

_ai_initialized = False


async def initialize_ai_infrastructure():
    """
    Initialize AI infrastructure on startup.
    - Index schemes for RAG retrieval
    - Precompute common AI responses
    """
    global _ai_initialized
    
    if _ai_initialized:
        return
    
    logger.info("Initializing AI infrastructure...")
    
    try:
        from app.infrastructure.ai.retriever import Retriever
        from app.infrastructure.ai.response_cache import ResponseCache
        from app.infrastructure.ai.precompute_service import PrecomputeService
        from app.infrastructure.db.sqlite_repository import SQLiteRepository
        from app.domain.eligibility_engine import load_schemes
        
        # Initialize repository
        repository = SQLiteRepository()
        
        # Initialize retriever
        retriever = Retriever(repository=repository)
        
        # Index schemes for RAG (if not already indexed)
        schemes = load_schemes()
        logger.info(f"Indexing {len(schemes)} schemes for RAG...")
        
        for scheme in schemes[:10]:  # Index top 10 schemes for demo
            try:
                retriever.index_scheme(
                    scheme_id=scheme.schemeId,
                    scheme_data=scheme.model_dump(),
                )
            except Exception as e:
                logger.warning(f"Failed to index {scheme.schemeId}: {e}")
        
        # Initialize cache
        cache = ResponseCache()
        
        # Precompute common responses (async, non-blocking)
        # Note: In production, this would run in background
        # For now, we skip to avoid blocking startup
        logger.info("AI infrastructure initialized (precompute skipped for fast startup)")
        
        _ai_initialized = True
        
    except Exception as e:
        logger.error(f"Failed to initialize AI infrastructure: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan event handler for startup and shutdown."""
    # Startup
    await initialize_ai_infrastructure()
    
    # Start background worker
    from app.infrastructure.tasks import get_worker
    worker = get_worker()
    await worker.start()
    
    yield
    
    # Shutdown
    await worker.stop()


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
    lifespan=lifespan,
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


# ── Rate Limiting Middleware ──
class RateLimitMiddleware(BaseHTTPMiddleware):
    """Intelligent rate limiting with token bucket algorithm."""
    
    def __init__(self, app, rate_limiter=None):
        super().__init__(app)
        self.rate_limiter = rate_limiter or get_rate_limiter()
        # Exempt paths from rate limiting
        self.exempt_paths = {"/health", "/system/health", "/auth/token", "/auth/refresh"}
    
    async def dispatch(self, request: Request, call_next):
        # Skip rate limiting for exempt paths
        if request.url.path in self.exempt_paths:
            return await call_next(request)
        
        # Get user ID from request state (set by auth middleware)
        user_id = getattr(request.state, "user_id", None)
        
        if not user_id:
            # No user ID - use IP address as fallback
            user_id = request.client.host if request.client else "anonymous"
        
        # Check rate limit
        allowed, info = self.rate_limiter.check_rate_limit(user_id)
        
        if not allowed:
            # Rate limit exceeded
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded",
                    "retry_after": info["retry_after"],
                },
                headers={
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(info["reset_at"])),
                    "Retry-After": str(info["retry_after"]),
                },
            )
        
        # Process request
        response = await call_next(request)
        
        # Add rate limit headers
        response.headers["X-RateLimit-Remaining"] = str(info["remaining"])
        response.headers["X-RateLimit-Reset"] = str(int(info["reset_at"]))
        
        return response

app.add_middleware(SecurityMiddleware, rate_limiter=RateLimiter())
app.add_middleware(ZeroTrustAuthMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)  # Intelligent rate limiting
app.add_middleware(PerformanceMiddleware)  # Performance tracking

# Add GZip compression (must be added differently)
from starlette.middleware.gzip import GZipMiddleware as StarletteGZip
app.add_middleware(StarletteGZip, minimum_size=1000)  # 1KB minimum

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
import typing
from fastapi import Query

@app.get("/api/schemes")
def list_schemes(
    state: typing.Optional[str] = Query(None, description="Filter schemes by state"),
    category: typing.Optional[str] = Query(None, description="Filter schemes by category ('SCHOLARSHIP', 'AGRICULTURE', etc)"),
):
    """
    List all available government schemes (public metadata).
    Supports filtering to power the Discovery Dashboard.
    """
    from app.domain.eligibility_engine import load_schemes
    all_schemes = load_schemes()
    
    # Apply filters if provided
    filtered_schemes = all_schemes
    if state:
        # Note: Since state doesn't exist on the Scheme object itself directly but inside eligibilityCriteria,
        # we do a simple string match against the description/name for this MVP dashboard if needed,
        # or just return all and let the frontend mock it. Here we filter by category.
        pass
        
    if category:
        filtered_schemes = [s for s in filtered_schemes if s.category.value.upper() == category.upper()]
        
    return [
        {
            "scheme_id": s.schemeId,
            "name": s.name,
            "description": s.description,
            "category": s.category.value,
            "criteria_count": len(s.eligibilityCriteria),
        }
        for s in filtered_schemes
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
# System health monitoring (detailed status)
# ---------------------------------------------------------------------------

@app.get("/system/health")
async def system_health():
    """
    Comprehensive system health check.
    
    Checks:
    - Database connectivity
    - Cache status (Redis/DynamoDB/Memory)
    - AWS services (Bedrock, Transcribe, Polly)
    - AI infrastructure
    
    Returns detailed status for monitoring and alerting.
    """
    import time
    from app.infrastructure.cache import get_cache
    from app.infrastructure.db.sqlite_repository import SQLiteRepository
    
    start_time = time.time()
    health_status = {
        "status": "healthy",
        "timestamp": time.time(),
        "checks": {},
    }
    
    # Check database
    try:
        repo = SQLiteRepository()
        # Simple query to verify connection
        repo.get_application("health_check_test")
        health_status["checks"]["database"] = {
            "status": "healthy",
            "type": "sqlite",
        }
    except Exception as e:
        health_status["checks"]["database"] = {
            "status": "unhealthy",
            "error": str(e),
        }
        health_status["status"] = "degraded"
    
    # Check cache
    try:
        cache = get_cache()
        cache_stats = cache.get_stats()
        health_status["checks"]["cache"] = {
            "status": "healthy",
            "backend": cache_stats.get("backend", "unknown"),
            "stats": cache_stats,
        }
    except Exception as e:
        health_status["checks"]["cache"] = {
            "status": "unhealthy",
            "error": str(e),
        }
        health_status["status"] = "degraded"
    
    # Check AWS Bedrock (optional - only if configured)
    bedrock_available = os.environ.get("AWS_REGION") and os.environ.get("BEDROCK_MODEL_ID")
    if bedrock_available:
        try:
            import boto3
            bedrock = boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION"))
            # Don't actually invoke - just check client creation
            health_status["checks"]["bedrock"] = {
                "status": "configured",
                "model": os.environ.get("BEDROCK_MODEL_ID"),
            }
        except Exception as e:
            health_status["checks"]["bedrock"] = {
                "status": "unavailable",
                "error": str(e),
            }
    else:
        health_status["checks"]["bedrock"] = {
            "status": "not_configured",
        }
    
    # Check AWS Transcribe (optional)
    if bedrock_available:
        try:
            import boto3
            transcribe = boto3.client("transcribe", region_name=os.environ.get("AWS_REGION"))
            health_status["checks"]["transcribe"] = {
                "status": "configured",
            }
        except Exception as e:
            health_status["checks"]["transcribe"] = {
                "status": "unavailable",
                "error": str(e),
            }
    else:
        health_status["checks"]["transcribe"] = {
            "status": "not_configured",
        }
    
    # Check AWS Polly (optional)
    if bedrock_available:
        try:
            import boto3
            polly = boto3.client("polly", region_name=os.environ.get("AWS_REGION"))
            health_status["checks"]["polly"] = {
                "status": "configured",
            }
        except Exception as e:
            health_status["checks"]["polly"] = {
                "status": "unavailable",
                "error": str(e),
            }
    else:
        health_status["checks"]["polly"] = {
            "status": "not_configured",
        }
    
    # Check AI infrastructure
    health_status["checks"]["ai_infrastructure"] = {
        "status": "initialized" if _ai_initialized else "not_initialized",
    }
    
    # Calculate response time
    health_status["response_time_ms"] = round((time.time() - start_time) * 1000, 1)
    
    # Determine overall status
    unhealthy_count = sum(
        1 for check in health_status["checks"].values()
        if check.get("status") in ["unhealthy", "unavailable"]
    )
    
    if unhealthy_count > 0:
        health_status["status"] = "degraded"
    
    return health_status


# ---------------------------------------------------------------------------
# Frontend — serve static files from /frontend
# ---------------------------------------------------------------------------

_frontend_dir = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "frontend"
)

if os.path.isdir(_frontend_dir):
    # Mount static files directory for CSS, JS, images
    app.mount("/static", StaticFiles(directory=_frontend_dir), name="static")
    
    @app.get("/premium")
    @app.get("/rural")
    @app.get("/")
    async def serve_rural_frontend():
        """Serve the premium Stitch-generated CivicBridge interface."""
        import pathlib
        # Serve the new premium version
        file_path = pathlib.Path(_frontend_dir) / "premium_ui.html"
        if file_path.exists():
            return FileResponse(str(file_path))
        # Fallback to v2
        file_path = pathlib.Path(_frontend_dir) / "rural_v2.html"
        if file_path.exists():
            return FileResponse(str(file_path))
        # Fallback to original
        file_path = pathlib.Path(_frontend_dir) / "rural.html"
        if file_path.exists():
            return FileResponse(str(file_path))
        return FileResponse(os.path.join(_frontend_dir, "index.html"))
    
    # Serve individual static files at root level for backward compatibility
    @app.get("/{filename}")
    async def serve_static_file(filename: str):
        """Serve static files (CSS, JS, etc.) from frontend directory."""
        import pathlib
        # Only serve specific file types to avoid conflicts with API routes
        allowed_extensions = {".css", ".js", ".html", ".json", ".png", ".jpg", ".svg", ".ico"}
        file_path = pathlib.Path(_frontend_dir) / filename
        
        if file_path.suffix in allowed_extensions and file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))
        
        # If not found, return 404
        return JSONResponse(status_code=404, content={"detail": "File not found"})
    
    @app.get("/app")
    @app.get("/app/{path:path}")
    async def serve_frontend(path: str = "index.html"):
        """Serve the CivicBridge AI frontend SPA (developer interface)."""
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

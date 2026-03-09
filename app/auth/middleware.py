"""
CivicBridge AI — Zero-Trust Authentication Middleware
JWT-based authentication with short-lived access tokens (15 min),
refresh token rotation, and request nonce replay prevention.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import secrets
import time
from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ACCESS_TOKEN_EXPIRY_SECONDS = 900  # 15 minutes
REFRESH_TOKEN_EXPIRY_SECONDS = 604800  # 7 days
NONCE_CACHE_TTL_SECONDS = 900  # Match access token lifetime
NONCE_CACHE_MAX_SIZE = 10000

# Paths that do NOT require authentication
PUBLIC_PATHS = {
    "/health",
    "/docs",
    "/redoc",
    "/openapi.json",
    "/auth/token",
    "/auth/refresh",
    "/",
    "/rural",
    "/rural.html",
    "/rural.css",
    "/rural.js",
    "/sw.js",
    "/app.js",
    "/styles.css",
    "/index.html",
    "/check-eligibility",
    "/suggest-opportunities",
    "/apply",
    "/translate",
}

JWT_SECRET_KEY = os.environ.get(
    "JWT_SECRET_KEY",
    "civicbridge-dev-jwt-secret-change-in-production",
)
JWT_ALGORITHM = "HS256"


# ---------------------------------------------------------------------------
# Minimal JWT Implementation (no PyJWT dependency required)
# ---------------------------------------------------------------------------

def _b64url_encode(data: bytes) -> str:
    """Base64url encode without padding."""
    import base64
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(s: str) -> bytes:
    """Base64url decode with padding restoration."""
    import base64
    padding = 4 - len(s) % 4
    if padding != 4:
        s += "=" * padding
    return base64.urlsafe_b64decode(s)


def _jwt_sign(payload: dict, secret: str = JWT_SECRET_KEY) -> str:
    """Create a signed JWT token (HS256)."""
    header = {"alg": JWT_ALGORITHM, "typ": "JWT"}
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_b64}.{payload_b64}"
    signature = hmac.new(
        secret.encode("utf-8"),
        signing_input.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    sig_b64 = _b64url_encode(signature)
    return f"{signing_input}.{sig_b64}"


def _jwt_decode(token: str, secret: str = JWT_SECRET_KEY) -> dict:
    """Decode and verify a JWT token. Raises ValueError on any failure."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid token format")

    header_b64, payload_b64, sig_b64 = parts

    # Verify signature
    signing_input = f"{header_b64}.{payload_b64}"
    expected_sig = hmac.new(
        secret.encode("utf-8"),
        signing_input.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    actual_sig = _b64url_decode(sig_b64)

    if not hmac.compare_digest(expected_sig, actual_sig):
        raise ValueError("Invalid token signature")

    # Decode payload
    payload = json.loads(_b64url_decode(payload_b64))

    # Check expiry
    exp = payload.get("exp")
    if exp and time.time() > exp:
        raise ValueError("Token expired")

    return payload


# ---------------------------------------------------------------------------
# Nonce Cache (replay prevention)
# ---------------------------------------------------------------------------

class NonceCache:
    """TTL-bounded LRU cache of used nonces to prevent replay attacks."""

    def __init__(self, max_size: int = NONCE_CACHE_MAX_SIZE, ttl: int = NONCE_CACHE_TTL_SECONDS):
        self._cache: OrderedDict[str, float] = OrderedDict()
        self._max_size = max_size
        self._ttl = ttl

    def check_and_store(self, nonce: str) -> bool:
        """
        Check if nonce was seen before. Returns True if nonce is fresh (allowed).
        Returns False if nonce is a replay.
        """
        now = time.time()
        self._evict_expired(now)

        if nonce in self._cache:
            return False  # Replay detected

        # Store nonce
        self._cache[nonce] = now
        if len(self._cache) > self._max_size:
            self._cache.popitem(last=False)

        return True

    def _evict_expired(self, now: float) -> None:
        """Remove expired nonces."""
        expired_keys = [k for k, ts in self._cache.items() if now - ts > self._ttl]
        for k in expired_keys:
            del self._cache[k]


# ---------------------------------------------------------------------------
# Refresh Token Store (in-memory; use DynamoDB/Redis in production)
# ---------------------------------------------------------------------------

class RefreshTokenStore:
    """Single-use refresh token storage with rotation."""

    def __init__(self):
        # token_hash -> {user_id, role, expires_at}
        self._tokens: Dict[str, Dict[str, Any]] = {}

    def issue(self, user_id: str, role: str) -> str:
        """Issue a new refresh token."""
        token = secrets.token_urlsafe(48)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        self._tokens[token_hash] = {
            "user_id": user_id,
            "role": role,
            "expires_at": time.time() + REFRESH_TOKEN_EXPIRY_SECONDS,
        }
        self._cleanup()
        return token

    def consume(self, token: str) -> Optional[Dict[str, Any]]:
        """
        Validate and consume a refresh token (single-use).
        Returns user info dict or None if invalid/expired.
        """
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        entry = self._tokens.pop(token_hash, None)
        if entry is None:
            return None
        if time.time() > entry["expires_at"]:
            return None
        return {"user_id": entry["user_id"], "role": entry["role"]}

    def _cleanup(self) -> None:
        """Remove expired tokens."""
        now = time.time()
        expired = [k for k, v in self._tokens.items() if now > v["expires_at"]]
        for k in expired:
            del self._tokens[k]


# ---------------------------------------------------------------------------
# Token Generation
# ---------------------------------------------------------------------------

_refresh_store = RefreshTokenStore()
_nonce_cache = NonceCache()


def generate_access_token(user_id: str, role: str) -> str:
    """Generate a short-lived JWT access token (15 min)."""
    now = time.time()
    payload = {
        "sub": user_id,
        "role": role,
        "iat": int(now),
        "exp": int(now + ACCESS_TOKEN_EXPIRY_SECONDS),
        "jti": secrets.token_urlsafe(16),
    }
    return _jwt_sign(payload)


def generate_token_pair(user_id: str, role: str) -> Dict[str, str]:
    """Generate access + refresh token pair."""
    access_token = generate_access_token(user_id, role)
    refresh_token = _refresh_store.issue(user_id, role)
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRY_SECONDS,
    }


def rotate_refresh_token(refresh_token: str) -> Optional[Dict[str, str]]:
    """
    Consume the old refresh token and issue a new token pair.
    Returns None if the refresh token is invalid.
    """
    user_info = _refresh_store.consume(refresh_token)
    if user_info is None:
        return None
    return generate_token_pair(user_info["user_id"], user_info["role"])


# ---------------------------------------------------------------------------
# Auth Middleware
# ---------------------------------------------------------------------------

class ZeroTrustAuthMiddleware(BaseHTTPMiddleware):
    """
    Zero-Trust authentication middleware.
    - Validates JWT bearer token on every request
    - Enforces request nonce for replay prevention
    - Injects user_id and role into request.state
    """

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        
        # Normalize path (but keep root "/")
        if path != "/":
            path = path.rstrip("/")

        # Skip auth for public paths and frontend routes
        # IMPORTANT: "/app/" (frontend) must NOT match "/apply" or "/appeal"
        if (
            path in PUBLIC_PATHS
            or path.startswith("/auth/")
            or path == "/app" or path.startswith("/app/")
            or path.startswith("/api/schemes")
            or path.startswith("/static/")
        ):
            return await call_next(request)
        
        # Check if it's a static file request (CSS, JS, images, etc.)
        import pathlib
        file_extensions = {".css", ".js", ".html", ".json", ".png", ".jpg", ".svg", ".ico"}
        if pathlib.Path(path).suffix in file_extensions:
            return await call_next(request)

        # --- Extract and validate JWT ---
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return JSONResponse(
                status_code=401,
                content={"detail": "Missing or invalid Authorization header"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        token = auth_header[7:]  # Strip "Bearer "

        try:
            payload = _jwt_decode(token)
        except ValueError as e:
            return JSONResponse(
                status_code=401,
                content={"detail": f"Invalid token: {e}"},
                headers={"WWW-Authenticate": "Bearer"},
            )

        # --- Nonce validation (replay prevention) ---
        nonce = request.headers.get("X-Request-Nonce", "")
        if nonce:
            if not _nonce_cache.check_and_store(nonce):
                return JSONResponse(
                    status_code=409,
                    content={"detail": "Request nonce already used (replay detected)"},
                )

        # --- Inject auth context into request state ---
        request.state.user_id = payload.get("sub", "")
        request.state.role = payload.get("role", "")
        request.state.token_jti = payload.get("jti", "")

        # --- RBAC enforcement ---
        from app.auth.rbac import check_rbac
        rbac_response = check_rbac(request, path)
        if rbac_response is not None:
            return rbac_response

        response = await call_next(request)
        return response

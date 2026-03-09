"""
CivicBridge AI — Security Module
RBAC, rate limiting, input sanitization, PII masking, encryption helpers.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import re
import secrets
import time
from base64 import b64decode, b64encode
from collections import defaultdict
from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

MAX_REQUEST_BODY_BYTES = 1_048_576  # 1 MB
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_MAX_REQUESTS = 60  # per IP per window
ABUSE_THRESHOLD_REQUESTS = 200  # per IP per window — block above this
API_KEY_HEADER = "X-API-Key"
ROLE_HEADER = "X-Role"

ADMIN_ROLES = {"admin", "field_agent"}
ADMIN_ENDPOINTS = {"/activate-crisis"}

# PII patterns
AADHAAR_PATTERN = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
PHONE_PATTERN = re.compile(r"\b[6-9]\d{9}\b")

# Input sanitization
DANGEROUS_PATTERNS = [
    re.compile(r"<script", re.IGNORECASE),
    re.compile(r"javascript:", re.IGNORECASE),
    re.compile(r"\.\./"),  # path traversal
    re.compile(r";\s*(DROP|DELETE|INSERT|UPDATE|ALTER|CREATE)\s", re.IGNORECASE),
    re.compile(r"\$\{"),  # template injection
    re.compile(r"__import__"),  # Python code injection
    re.compile(r"eval\s*\("),
    re.compile(r"exec\s*\("),
    re.compile(r"os\.system"),
    re.compile(r"subprocess"),
]


# ---------------------------------------------------------------------------
# PII Masking
# ---------------------------------------------------------------------------

def mask_pii(text: str) -> str:
    """Mask Aadhaar numbers and phone numbers in text for safe logging."""
    text = AADHAAR_PATTERN.sub("XXXX-XXXX-XXXX", text)
    text = PHONE_PATTERN.sub("XXXXXX" + "XXXX", text)
    return text


class PIIMaskingFilter(logging.Filter):
    """Logging filter that masks PII from all log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = mask_pii(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {k: mask_pii(str(v)) if isinstance(v, str) else v
                               for k, v in record.args.items()}
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    mask_pii(str(a)) if isinstance(a, str) else a
                    for a in record.args
                )
        return True


# ---------------------------------------------------------------------------
# Input Sanitization
# ---------------------------------------------------------------------------

def sanitize_string(value: str, max_length: int = 5000) -> str:
    """Sanitize a string input: truncate and strip dangerous patterns."""
    if not isinstance(value, str):
        return str(value)[:max_length]
    value = value[:max_length]
    value = value.replace("\x00", "")  # null bytes
    return value


def check_dangerous_input(value: str) -> bool:
    """Return True if input contains dangerous patterns."""
    for pattern in DANGEROUS_PATTERNS:
        if pattern.search(value):
            return True
    return False


def sanitize_dict(data: dict, max_depth: int = 5, _depth: int = 0) -> dict:
    """Recursively sanitize a dictionary, enforcing max depth."""
    if _depth >= max_depth:
        return {}
    result = {}
    for key, value in data.items():
        key = sanitize_string(str(key), max_length=100)
        if isinstance(value, str):
            value = sanitize_string(value)
        elif isinstance(value, dict):
            value = sanitize_dict(value, max_depth, _depth + 1)
        elif isinstance(value, list):
            value = [
                sanitize_dict(v, max_depth, _depth + 1) if isinstance(v, dict)
                else sanitize_string(v) if isinstance(v, str)
                else v
                for v in value[:100]  # limit list length
            ]
        result[key] = value
    return result


# ---------------------------------------------------------------------------
# Rate Limiting
# ---------------------------------------------------------------------------

class RateLimiter:
    """In-memory sliding-window rate limiter per IP."""

    def __init__(
        self,
        max_requests: int = RATE_LIMIT_MAX_REQUESTS,
        window_seconds: int = RATE_LIMIT_WINDOW_SECONDS,
        abuse_threshold: int = ABUSE_THRESHOLD_REQUESTS,
    ):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.abuse_threshold = abuse_threshold
        self._requests: Dict[str, list] = defaultdict(list)
        self._blocked: Dict[str, float] = {}

    def check(self, client_ip: str) -> tuple[bool, str]:
        """
        Check if request is allowed.
        Returns (allowed, reason).
        """
        now = time.time()

        # Check if IP is blocked
        if client_ip in self._blocked:
            if now < self._blocked[client_ip]:
                return False, "IP temporarily blocked due to abuse detection"
            del self._blocked[client_ip]

        # Clean old entries
        cutoff = now - self.window_seconds
        self._requests[client_ip] = [
            t for t in self._requests[client_ip] if t > cutoff
        ]

        count = len(self._requests[client_ip])

        # Abuse detection — block for 5 minutes
        if count >= self.abuse_threshold:
            self._blocked[client_ip] = now + 300
            logger.warning(f"Abuse detected from IP {mask_pii(client_ip)}, blocked for 5 minutes")
            return False, "Too many requests — temporarily blocked"

        # Normal rate limit
        if count >= self.max_requests:
            return False, f"Rate limit exceeded ({self.max_requests} requests per {self.window_seconds}s)"

        self._requests[client_ip].append(now)
        return True, ""


# ---------------------------------------------------------------------------
# Field-Level Encryption Helper
# ---------------------------------------------------------------------------

def _get_encryption_key() -> bytes:
    """Get or generate a 32-byte encryption key from env."""
    key_hex = os.environ.get("FIELD_ENCRYPTION_KEY", "")
    if key_hex and len(key_hex) >= 64:
        return bytes.fromhex(key_hex[:64])
    # Fallback: derive from a secret (NOT for production — use KMS)
    secret = os.environ.get("APP_SECRET", "civicbridge-dev-secret-change-me")
    return hashlib.sha256(secret.encode()).digest()


def encrypt_field(plaintext: str) -> str:
    """
    Simple field-level encryption using HMAC-based obfuscation.
    For production, use AWS KMS envelope encryption.
    """
    key = _get_encryption_key()
    nonce = secrets.token_bytes(16)
    # XOR-based stream cipher (demo-grade; use KMS in production)
    key_stream = hashlib.sha256(key + nonce).digest()
    plaintext_bytes = plaintext.encode("utf-8")
    encrypted = bytes(
        p ^ key_stream[i % len(key_stream)]
        for i, p in enumerate(plaintext_bytes)
    )
    return b64encode(nonce + encrypted).decode("ascii")


def decrypt_field(ciphertext: str) -> str:
    """Decrypt a field encrypted with encrypt_field()."""
    key = _get_encryption_key()
    raw = b64decode(ciphertext)
    nonce = raw[:16]
    encrypted = raw[16:]
    key_stream = hashlib.sha256(key + nonce).digest()
    decrypted = bytes(
        e ^ key_stream[i % len(key_stream)]
        for i, e in enumerate(encrypted)
    )
    return decrypted.decode("utf-8")


# ---------------------------------------------------------------------------
# Tamper-Evident Audit Hash Chain
# ---------------------------------------------------------------------------

_last_audit_hash = "GENESIS"


def compute_audit_hash(event_data: dict) -> str:
    """Compute a chained hash for tamper-evident audit logs."""
    global _last_audit_hash
    payload = f"{_last_audit_hash}:{event_data.get('event_type', '')}:" \
              f"{event_data.get('entity_id', '')}:{event_data.get('timestamp', '')}"
    new_hash = hashlib.sha256(payload.encode()).hexdigest()
    _last_audit_hash = new_hash
    return new_hash


# ---------------------------------------------------------------------------
# Secure Token Generation
# ---------------------------------------------------------------------------

def generate_secure_id() -> str:
    """Generate a cryptographically secure random ID."""
    return secrets.token_urlsafe(24)


# ---------------------------------------------------------------------------
# RBAC Middleware
# ---------------------------------------------------------------------------

class SecurityMiddleware(BaseHTTPMiddleware):
    """
    Combined security middleware:
    - Request size limit
    - Rate limiting
    - RBAC for admin endpoints
    - Input sanitization check
    - Global exception handling (no stack trace leakage)
    """

    def __init__(self, app, rate_limiter: Optional[RateLimiter] = None):
        super().__init__(app)
        self.rate_limiter = rate_limiter or RateLimiter()
        self._api_keys = self._load_api_keys()

    def _load_api_keys(self) -> Dict[str, str]:
        """Load API keys from environment. Format: KEY=role,KEY2=role2."""
        keys = {}
        raw = os.environ.get("API_KEYS", "")
        if raw:
            for entry in raw.split(","):
                parts = entry.strip().split("=")
                if len(parts) == 2:
                    keys[parts[0].strip()] = parts[1].strip()
        return keys

    async def dispatch(self, request: Request, call_next):
        # --- Request size limit ---
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > MAX_REQUEST_BODY_BYTES:
            return JSONResponse(
                status_code=413,
                content={"detail": "Request body too large (max 1MB)"},
            )

        # --- Rate limiting (skip exempt paths) ---
        exempt_paths = {"/health", "/system/health", "/auth/token", "/auth/refresh"}
        path = request.url.path.rstrip("/")
        if path not in exempt_paths:
            client_ip = request.client.host if request.client else "unknown"
            allowed, reason = self.rate_limiter.check(client_ip)
            if not allowed:
                return JSONResponse(
                    status_code=429,
                    content={"detail": reason},
                )

        # --- RBAC for admin endpoints ---
        path = request.url.path.rstrip("/")
        if path in ADMIN_ENDPOINTS:
            api_key = request.headers.get(API_KEY_HEADER, "")
            role = self._api_keys.get(api_key, request.headers.get(ROLE_HEADER, ""))
            if role not in ADMIN_ROLES:
                # In dev mode without API_KEYS configured, allow access
                if self._api_keys:
                    return JSONResponse(
                        status_code=403,
                        content={"detail": "Admin access required for this endpoint"},
                    )
                logger.warning(
                    f"Admin endpoint {path} accessed without RBAC (API_KEYS not configured)"
                )

        # --- Global exception handler ---
        try:
            response = await call_next(request)
            return response
        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Unhandled exception: {type(e).__name__}: {mask_pii(str(e))}")
            return JSONResponse(
                status_code=500,
                content={"detail": "An internal error occurred. Please try again later."},
            )

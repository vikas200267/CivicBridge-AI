"""
CivicBridge AI — Role-Based Access Control (RBAC)
Enforces Zero-Trust role authorization for all endpoints.
Roles: citizen, admin, auditor
"""
from __future__ import annotations

import logging
from typing import Set

from fastapi import HTTPException, Request
from starlette.responses import JSONResponse

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Role Definitions
# ---------------------------------------------------------------------------

ROLES = {"citizen", "admin", "auditor"}

# Endpoint → allowed roles mapping
ENDPOINT_ROLES = {
    # Citizen endpoints
    "/check-eligibility": {"citizen", "admin", "auditor"},
    "/suggest-opportunities": {"citizen", "admin", "auditor"},
    "/apply": {"citizen", "admin"},
    "/appeal": {"citizen", "admin"},
    "/translate": {"citizen", "admin", "auditor"},
    # Status — all roles can read
    "/status": {"citizen", "admin", "auditor"},
    "/opportunities": {"citizen", "admin", "auditor"},
    # Admin-only endpoints
    "/activate-crisis": {"admin"},
    "/admin": {"admin"},
    "/sync": {"admin"},
    # Auth endpoints — public (no RBAC check)
    "/auth/token": set(),
    "/auth/refresh": set(),
    "/health": set(),
}


def get_allowed_roles(path: str) -> Set[str]:
    """
    Get allowed roles for a given path.
    Handles parameterized routes like /status/{application_id}.
    """
    # Direct match
    if path in ENDPOINT_ROLES:
        return ENDPOINT_ROLES[path]

    # Parameterized route matching
    path_parts = path.strip("/").split("/")
    if len(path_parts) >= 1:
        base_path = f"/{path_parts[0]}"
        if base_path in ENDPOINT_ROLES:
            return ENDPOINT_ROLES[base_path]

    # Default: no access
    return set()


def check_rbac(request: Request, path: str) -> JSONResponse | None:
    """
    Check if the authenticated user has the required role for the endpoint.
    Returns None if authorized, or a JSONResponse with 403 if not.

    Must be called AFTER authentication middleware has set request.state.role.
    """
    allowed_roles = get_allowed_roles(path)

    # Empty set = public endpoint (no RBAC check)
    if not allowed_roles:
        return None

    role = getattr(request.state, "role", "")

    if not role:
        logger.warning(f"RBAC denied: no role set for path {path}")
        return JSONResponse(
            status_code=403,
            content={"detail": "Access denied: no role assigned"},
        )

    if role not in allowed_roles:
        logger.warning(f"RBAC denied: role '{role}' not in {allowed_roles} for {path}")
        return JSONResponse(
            status_code=403,
            content={"detail": "Access denied: insufficient permissions"},
        )

    return None


def require_role(*roles: str):
    """
    FastAPI dependency that checks if the current user has one of the required roles.
    Usage: @router.post("/endpoint", dependencies=[Depends(require_role("admin"))])
    """
    allowed = set(roles)

    async def _check(request: Request):
        role = getattr(request.state, "role", "")
        if role not in allowed:
            raise HTTPException(
                status_code=403,
                detail=f"Access denied: role '{role}' not authorized",
            )

    return _check

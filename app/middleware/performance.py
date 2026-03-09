"""
CivicBridge AI — Performance Middleware
Request tracking, compression, and metrics collection.
"""
from __future__ import annotations

import logging
import secrets
import time
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.middleware.gzip import GZipMiddleware

logger = logging.getLogger(__name__)


class PerformanceMiddleware(BaseHTTPMiddleware):
    """
    Track request performance and add metrics.
    
    Features:
    - Request ID generation
    - Latency tracking
    - CloudWatch metrics logging
    - Performance headers
    """
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        # Generate request ID
        request_id = request.headers.get("X-Request-ID") or secrets.token_hex(8)
        request.state.request_id = request_id
        
        # Extract user ID from JWT if available
        user_id = getattr(request.state, "user_id", "anonymous")
        
        # Start timer
        start_time = time.time()
        
        # Process request
        try:
            response = await call_next(request)
        except Exception as e:
            # Log error with context
            latency_ms = (time.time() - start_time) * 1000
            logger.error(
                f"Request failed: {request.method} {request.url.path} "
                f"[{request_id}] user={user_id} latency={latency_ms:.1f}ms error={e}"
            )
            raise
        
        # Calculate latency
        latency_ms = (time.time() - start_time) * 1000
        
        # Add performance headers
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time"] = f"{latency_ms:.1f}ms"
        
        # Log metrics (structured for CloudWatch)
        log_metrics(
            endpoint=request.url.path,
            method=request.method,
            status_code=response.status_code,
            latency_ms=latency_ms,
            request_id=request_id,
            user_id=user_id,
        )
        
        return response


def log_metrics(
    endpoint: str,
    method: str,
    status_code: int,
    latency_ms: float,
    request_id: str,
    user_id: str,
) -> None:
    """
    Log structured metrics for CloudWatch.
    
    Format optimized for CloudWatch Logs Insights queries.
    """
    import json
    
    metric = {
        "metric_type": "api_request",
        "endpoint": endpoint,
        "method": method,
        "status_code": status_code,
        "latency_ms": round(latency_ms, 1),
        "request_id": request_id,
        "user_id": user_id,
        "timestamp": time.time(),
        "success": 200 <= status_code < 400,
    }
    
    # Emit as structured JSON
    logger.info(f"API_METRICS: {json.dumps(metric)}")
    
    # Warn on slow requests
    if latency_ms > 1000:
        logger.warning(
            f"Slow request: {method} {endpoint} took {latency_ms:.1f}ms "
            f"[{request_id}]"
        )


class CompressionMiddleware:
    """
    Wrapper for GZip middleware with optimized settings.
    
    Compresses responses >1KB for mobile users.
    
    Note: Use app.add_middleware(GZipMiddleware, minimum_size=1000) instead.
    """
    pass

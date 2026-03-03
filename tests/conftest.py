"""
CivicBridge AI — Test Configuration
Resets per-request rate limiter between test classes to prevent
throttling during rapid test execution.
"""
import pytest


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Reset the in-memory rate limiter before each test to prevent cross-test throttling."""
    try:
        from app.security.middleware import SecurityMiddleware, RateLimiter
        # Get the middleware instance from the app and reset its rate limiter
        from app.main import app
        for middleware in app.user_middleware:
            if hasattr(middleware, 'kwargs') and 'rate_limiter' in middleware.kwargs:
                middleware.kwargs['rate_limiter'] = RateLimiter()
        # Also reset any singleton-like rate limiters
        RateLimiter._instances = {}
    except (ImportError, AttributeError):
        pass

    # Reset by clearing the internal state directly
    try:
        from app.main import app
        from starlette.middleware.base import BaseHTTPMiddleware
        # Walk the middleware stack to find SecurityMiddleware and reset it
        current = app.middleware_stack
        while current is not None:
            if hasattr(current, 'rate_limiter'):
                current.rate_limiter._requests.clear()
                current.rate_limiter._blocked.clear()
                break
            current = getattr(current, 'app', None)
    except (ImportError, AttributeError):
        pass

    yield

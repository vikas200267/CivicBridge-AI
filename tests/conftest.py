"""
CivicBridge AI — Test Configuration
Resets per-request rate limiter between test classes to prevent
throttling during rapid test execution.
"""
import pytest


@pytest.fixture
def token():
    """Generate a test JWT token for API integration tests."""
    from app.auth.middleware import generate_token_pair
    result = generate_token_pair("test_user", "citizen")
    return result["access_token"]


@pytest.fixture(autouse=True)
def reset_rate_limiter(monkeypatch):
    """Reset ALL rate limiters before each test to prevent cross-test throttling."""
    # 1. Reset the infrastructure token-bucket rate limiter singleton
    try:
        import app.infrastructure.throttle.rate_limiter as rl_mod
        rl_mod._rate_limiter_instance = None
    except ImportError:
        pass

    # 2. Monkeypatch the SecurityMiddleware RateLimiter.check to always allow
    try:
        from app.security.middleware import RateLimiter as SecurityRateLimiter
        monkeypatch.setattr(
            SecurityRateLimiter,
            "check",
            lambda self, client_ip: (True, ""),
        )
    except ImportError:
        pass

    # 3. Clear the unified cache (fixes opportunity cache isolation between tests)
    try:
        from app.infrastructure.cache import get_cache
        cache = get_cache()
        if hasattr(cache, "clear"):
            cache.clear()
        elif hasattr(cache, "_data"):
            cache._data.clear()
    except ImportError:
        pass

    yield

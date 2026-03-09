"""
CivicBridge AI — Intelligent Rate Limiter
Token bucket algorithm with Redis/DynamoDB backend.

Limits:
- 100 requests/minute per user
- 20 burst capacity
"""
from __future__ import annotations

import logging
import time
from typing import Optional, Tuple

from app.infrastructure.cache import get_cache

logger = logging.getLogger(__name__)


class RateLimiter:
    """
    Token bucket rate limiter with distributed backend.
    
    Features:
    - Per-user rate limiting
    - Burst capacity
    - Graceful degradation
    - Redis/DynamoDB/Memory fallback
    """
    
    def __init__(
        self,
        rate_per_minute: int = 100,
        burst_capacity: int = 20,
    ):
        self.rate_per_minute = rate_per_minute
        self.burst_capacity = burst_capacity
        self.refill_rate = rate_per_minute / 60.0  # tokens per second
        self._cache = get_cache()
    
    def _get_bucket_key(self, user_id: str) -> str:
        """Generate cache key for user's token bucket."""
        return f"rate_limit:{user_id}"
    
    def check_rate_limit(self, user_id: str) -> Tuple[bool, dict]:
        """
        Check if request is allowed under rate limit.
        
        Returns:
            (allowed: bool, info: dict)
            
        Info dict contains:
            - remaining: tokens remaining
            - reset_at: timestamp when bucket refills
            - retry_after: seconds to wait if blocked
        """
        now = time.time()
        key = self._get_bucket_key(user_id)
        
        # Get current bucket state
        bucket = self._cache.get(key)
        
        if bucket is None:
            # First request - initialize bucket
            bucket = {
                "tokens": self.burst_capacity - 1,  # Consume 1 token
                "last_refill": now,
            }
            self._cache.set(key, bucket, ttl=120)  # 2 minute TTL
            
            return True, {
                "remaining": bucket["tokens"],
                "reset_at": now + 60,
                "retry_after": 0,
            }
        
        # Calculate token refill
        time_passed = now - bucket["last_refill"]
        tokens_to_add = time_passed * self.refill_rate
        
        # Update bucket
        bucket["tokens"] = min(
            self.burst_capacity,
            bucket["tokens"] + tokens_to_add
        )
        bucket["last_refill"] = now
        
        # Check if request allowed
        if bucket["tokens"] >= 1:
            # Allow request
            bucket["tokens"] -= 1
            self._cache.set(key, bucket, ttl=120)
            
            return True, {
                "remaining": int(bucket["tokens"]),
                "reset_at": now + (self.burst_capacity - bucket["tokens"]) / self.refill_rate,
                "retry_after": 0,
            }
        else:
            # Rate limit exceeded
            retry_after = (1 - bucket["tokens"]) / self.refill_rate
            
            return False, {
                "remaining": 0,
                "reset_at": now + retry_after,
                "retry_after": int(retry_after) + 1,
            }
    
    def get_stats(self, user_id: str) -> dict:
        """Get current rate limit stats for a user."""
        key = self._get_bucket_key(user_id)
        bucket = self._cache.get(key)
        
        if bucket is None:
            return {
                "tokens": self.burst_capacity,
                "rate_per_minute": self.rate_per_minute,
                "burst_capacity": self.burst_capacity,
            }
        
        now = time.time()
        time_passed = now - bucket["last_refill"]
        tokens_to_add = time_passed * self.refill_rate
        current_tokens = min(
            self.burst_capacity,
            bucket["tokens"] + tokens_to_add
        )
        
        return {
            "tokens": int(current_tokens),
            "rate_per_minute": self.rate_per_minute,
            "burst_capacity": self.burst_capacity,
            "last_refill": bucket["last_refill"],
        }


# Global rate limiter instance
_rate_limiter_instance: Optional[RateLimiter] = None


def get_rate_limiter() -> RateLimiter:
    """Get or create global rate limiter instance."""
    global _rate_limiter_instance
    if _rate_limiter_instance is None:
        import os
        if os.environ.get("ENVIRONMENT") == "test" or "pytest" in os.environ.get("PYTEST_CURRENT_TEST", ""):
            # Massive limit for test suite
            _rate_limiter_instance = RateLimiter(rate_per_minute=100000, burst_capacity=100000)
        else:
            _rate_limiter_instance = RateLimiter()
    return _rate_limiter_instance

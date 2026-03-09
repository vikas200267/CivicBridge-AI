"""
CivicBridge AI — Unified Cache Layer
High-performance caching for schemes, eligibility, opportunities, and AI responses.

Supports:
- Redis (preferred for speed)
- DynamoDB (fallback for persistence)
- In-memory (development fallback)
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# Cache TTL values (seconds)
TTL_SCHEMES = 86400  # 24 hours
TTL_ELIGIBILITY = 1800  # 30 minutes
TTL_OPPORTUNITIES = 600  # 10 minutes
TTL_AI_RESPONSES = 86400  # 24 hours
TTL_TRANSLATIONS = 86400  # 24 hours


class UnifiedCache:
    """
    Unified caching layer with Redis/DynamoDB/Memory fallback.
    
    Optimized for:
    - Fast lookups (<1ms for Redis)
    - Automatic TTL management
    - Graceful degradation
    """
    
    def __init__(
        self,
        redis_host: Optional[str] = None,
        redis_port: int = 6379,
        dynamodb_table: Optional[str] = None,
        region: str = "us-east-1",
    ):
        self.redis_client = None
        self.dynamodb_client = None
        self.dynamodb_table = dynamodb_table or os.environ.get(
            "CACHE_TABLE", "civicbridge_cache"
        )
        self.region = region
        
        # In-memory fallback
        self._memory_cache: Dict[str, tuple[Any, float]] = {}
        
        # Try Redis first (fastest)
        if redis_host or os.environ.get("REDIS_HOST"):
            try:
                import redis
                self.redis_client = redis.Redis(
                    host=redis_host or os.environ.get("REDIS_HOST", "localhost"),
                    port=redis_port,
                    decode_responses=False,  # Handle bytes for JSON
                    socket_connect_timeout=1,
                    socket_timeout=1,
                )
                # Test connection
                self.redis_client.ping()
                logger.info("✅ Redis cache initialized")
            except Exception as e:
                logger.warning(f"Redis unavailable: {e}")
                self.redis_client = None
        
        # Try DynamoDB as fallback (only if explicitly configured)
        if not self.redis_client and os.environ.get("USE_DYNAMODB_CACHE") == "true":
            try:
                import boto3
                self.dynamodb_client = boto3.client(
                    "dynamodb",
                    region_name=self.region,
                )
                # Test connection
                self.dynamodb_client.describe_table(TableName=self.dynamodb_table)
                logger.info(f"✅ DynamoDB cache initialized (table={self.dynamodb_table})")
            except Exception as e:
                logger.warning(f"DynamoDB unavailable: {e}")
                self.dynamodb_client = None
        
        if not self.redis_client and not self.dynamodb_client:
            logger.info("ℹ️  Using in-memory cache (development mode)")
    
    def _generate_key(self, prefix: str, identifier: str) -> str:
        """Generate cache key with prefix."""
        # Hash long identifiers
        if len(identifier) > 100:
            identifier = hashlib.sha256(identifier.encode()).hexdigest()[:16]
        return f"{prefix}:{identifier}"
    
    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache.
        
        Returns None if not found or expired.
        """
        try:
            # Try Redis first (fastest)
            if self.redis_client:
                value = self.redis_client.get(key)
                if value:
                    return json.loads(value)
            
            # Try DynamoDB
            elif self.dynamodb_client:
                response = self.dynamodb_client.get_item(
                    TableName=self.dynamodb_table,
                    Key={"cache_key": {"S": key}},
                )
                
                if "Item" in response:
                    # Check TTL
                    ttl = int(response["Item"].get("ttl", {}).get("N", "0"))
                    if ttl > int(time.time()):
                        data = response["Item"].get("data", {}).get("S", "{}")
                        return json.loads(data)
            
            # Try memory cache
            else:
                if key in self._memory_cache:
                    value, expiry = self._memory_cache[key]
                    if expiry > time.time():
                        return value
                    else:
                        del self._memory_cache[key]
        
        except Exception as e:
            logger.warning(f"Cache get failed for {key}: {e}")
        
        return None
    
    def set(self, key: str, value: Any, ttl: int) -> bool:
        """
        Set value in cache with TTL.
        
        Returns True if successful.
        """
        try:
            value_json = json.dumps(value)
            
            # Try Redis first
            if self.redis_client:
                self.redis_client.setex(key, ttl, value_json)
                return True
            
            # Try DynamoDB
            elif self.dynamodb_client:
                expiry_time = int(time.time()) + ttl
                self.dynamodb_client.put_item(
                    TableName=self.dynamodb_table,
                    Item={
                        "cache_key": {"S": key},
                        "data": {"S": value_json},
                        "ttl": {"N": str(expiry_time)},
                        "created_at": {"N": str(int(time.time()))},
                    },
                )
                return True
            
            # Use memory cache
            else:
                expiry = time.time() + ttl
                self._memory_cache[key] = (value, expiry)
                
                # Cleanup old entries (simple LRU)
                if len(self._memory_cache) > 1000:
                    now = time.time()
                    self._memory_cache = {
                        k: v for k, v in self._memory_cache.items()
                        if v[1] > now
                    }
                return True
        
        except Exception as e:
            logger.warning(f"Cache set failed for {key}: {e}")
            return False
    
    def delete(self, key: str) -> bool:
        """Delete key from cache."""
        try:
            if self.redis_client:
                self.redis_client.delete(key)
                return True
            elif self.dynamodb_client:
                self.dynamodb_client.delete_item(
                    TableName=self.dynamodb_table,
                    Key={"cache_key": {"S": key}},
                )
                return True
            else:
                if key in self._memory_cache:
                    del self._memory_cache[key]
                return True
        except Exception as e:
            logger.warning(f"Cache delete failed for {key}: {e}")
            return False
    
    # Convenience methods for specific cache types
    
    def get_scheme(self, scheme_id: str) -> Optional[Dict[str, Any]]:
        """Get cached scheme metadata."""
        key = self._generate_key("scheme", scheme_id)
        return self.get(key)
    
    def set_scheme(self, scheme_id: str, scheme_data: Dict[str, Any]) -> bool:
        """Cache scheme metadata."""
        key = self._generate_key("scheme", scheme_id)
        return self.set(key, scheme_data, TTL_SCHEMES)
    
    def get_eligibility(self, profile_hash: str) -> Optional[Dict[str, Any]]:
        """Get cached eligibility result."""
        key = self._generate_key("eligibility", profile_hash)
        return self.get(key)
    
    def set_eligibility(self, profile_hash: str, result: Dict[str, Any]) -> bool:
        """Cache eligibility result."""
        key = self._generate_key("eligibility", profile_hash)
        return self.set(key, result, TTL_ELIGIBILITY)
    
    def get_opportunities(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get cached opportunities."""
        key = self._generate_key("opportunities", user_id)
        return self.get(key)
    
    def set_opportunities(self, user_id: str, opportunities: Dict[str, Any]) -> bool:
        """Cache opportunities."""
        key = self._generate_key("opportunities", user_id)
        return self.set(key, opportunities, TTL_OPPORTUNITIES)
    
    def get_ai_response(self, response_hash: str) -> Optional[Dict[str, Any]]:
        """Get cached AI response."""
        key = self._generate_key("ai_response", response_hash)
        return self.get(key)
    
    def set_ai_response(self, response_hash: str, response: Dict[str, Any]) -> bool:
        """Cache AI response."""
        key = self._generate_key("ai_response", response_hash)
        return self.set(key, response, TTL_AI_RESPONSES)
    
    def get_translation(self, text_hash: str) -> Optional[Dict[str, Any]]:
        """Get cached translation."""
        key = self._generate_key("translation", text_hash)
        return self.get(key)
    
    def set_translation(self, text_hash: str, translation: Dict[str, Any]) -> bool:
        """Cache translation."""
        key = self._generate_key("translation", text_hash)
        return self.set(key, translation, TTL_TRANSLATIONS)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        stats = {
            "backend": "unknown",
            "memory_entries": len(self._memory_cache),
        }
        
        if self.redis_client:
            try:
                info = self.redis_client.info("stats")
                stats["backend"] = "redis"
                stats["hits"] = info.get("keyspace_hits", 0)
                stats["misses"] = info.get("keyspace_misses", 0)
                stats["hit_rate"] = (
                    stats["hits"] / (stats["hits"] + stats["misses"])
                    if (stats["hits"] + stats["misses"]) > 0
                    else 0
                )
            except Exception:
                pass
        elif self.dynamodb_client:
            stats["backend"] = "dynamodb"
        else:
            stats["backend"] = "memory"
        
        return stats


# Global cache instance
_cache_instance: Optional[UnifiedCache] = None


def get_cache() -> UnifiedCache:
    """Get or create global cache instance."""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = UnifiedCache()
    return _cache_instance

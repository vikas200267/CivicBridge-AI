"""
CivicBridge AI — Response Cache
Caches AI responses to reduce latency and Bedrock costs.

Cache strategy:
  - Cache key: SHA256(prompt + retrieved_context)
  - Storage: Redis (if available) or DynamoDB table
  - TTL: 24 hours
  - Cache only: policy simplification, eligibility explanation, translation
  - Never cache: crisis alerts, dynamic user-specific responses
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import time
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

# Cache TTL in seconds (24 hours)
CACHE_TTL_SECONDS = 86400


class ResponseCache:
    """
    AI response cache with Redis or DynamoDB backend.
    
    Reduces latency by caching frequently requested AI responses.
    """
    
    def __init__(
        self,
        use_redis: bool = False,
        redis_host: Optional[str] = None,
        redis_port: int = 6379,
        dynamodb_table: Optional[str] = None,
        region: str = "us-east-1",
    ):
        """
        Initialize response cache.
        
        Args:
            use_redis: If True, use Redis; otherwise use DynamoDB
            redis_host: Redis host (if use_redis=True)
            redis_port: Redis port
            dynamodb_table: DynamoDB table name for cache
            region: AWS region
        """
        self.use_redis = use_redis
        self._redis_client = None
        self._dynamodb_client = None
        self._dynamodb_table = dynamodb_table or os.environ.get(
            "AI_CACHE_TABLE", "civicbridge_ai_cache"
        )
        self.region = region
        
        # Try to initialize Redis if requested
        if use_redis:
            try:
                import redis
                self._redis_client = redis.Redis(
                    host=redis_host or os.environ.get("REDIS_HOST", "localhost"),
                    port=redis_port,
                    decode_responses=True,
                    socket_connect_timeout=2,
                )
                # Test connection
                self._redis_client.ping()
                logger.info("Initialized Redis cache")
            except Exception as e:
                logger.warning(f"Redis unavailable: {e}. Falling back to DynamoDB.")
                self.use_redis = False
                self._redis_client = None
        
        # Initialize DynamoDB if not using Redis
        if not self.use_redis:
            try:
                import boto3
                self._dynamodb_client = boto3.client(
                    "dynamodb",
                    region_name=self.region,
                )
                logger.info(f"Initialized DynamoDB cache (table={self._dynamodb_table})")
            except Exception as e:
                logger.warning(f"DynamoDB unavailable: {e}. Cache disabled.")
                self._dynamodb_client = None
    
    def _generate_cache_key(
        self,
        feature: str,
        prompt: str,
        context: str = "",
    ) -> str:
        """
        Generate cache key from feature, prompt, and context.
        
        Args:
            feature: Feature name (e.g., 'policy_simplifier')
            prompt: User prompt text
            context: Retrieved context (for RAG)
        
        Returns:
            SHA256 hash as cache key
        """
        # Combine all inputs
        combined = f"{feature}:{prompt}:{context}"
        
        # Generate SHA256 hash
        hash_obj = hashlib.sha256(combined.encode('utf-8'))
        cache_key = f"ai_cache:{feature}:{hash_obj.hexdigest()}"
        
        return cache_key
    
    def get(
        self,
        feature: str,
        prompt: str,
        context: str = "",
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached response.
        
        Args:
            feature: Feature name
            prompt: User prompt
            context: Retrieved context
        
        Returns:
            Cached response dict or None if not found
        """
        cache_key = self._generate_cache_key(feature, prompt, context)
        
        try:
            if self.use_redis and self._redis_client:
                # Redis lookup
                cached_json = self._redis_client.get(cache_key)
                if cached_json:
                    logger.info(f"Cache HIT (Redis): {feature}")
                    return json.loads(cached_json)
            
            elif self._dynamodb_client:
                # DynamoDB lookup
                response = self._dynamodb_client.get_item(
                    TableName=self._dynamodb_table,
                    Key={"cache_key": {"S": cache_key}},
                )
                
                if "Item" in response:
                    # Check TTL
                    ttl = int(response["Item"].get("ttl", {}).get("N", "0"))
                    if ttl > int(time.time()):
                        cached_data = response["Item"].get("response", {}).get("S", "{}")
                        logger.info(f"Cache HIT (DynamoDB): {feature}")
                        return json.loads(cached_data)
                    else:
                        logger.debug(f"Cache EXPIRED: {feature}")
        
        except Exception as e:
            logger.warning(f"Cache lookup failed: {e}")
        
        logger.debug(f"Cache MISS: {feature}")
        return None
    
    def set(
        self,
        feature: str,
        prompt: str,
        response: Dict[str, Any],
        context: str = "",
        ttl: int = CACHE_TTL_SECONDS,
    ) -> None:
        """
        Store response in cache.
        
        Args:
            feature: Feature name
            prompt: User prompt
            response: AI response to cache
            context: Retrieved context
            ttl: Time-to-live in seconds
        """
        cache_key = self._generate_cache_key(feature, prompt, context)
        response_json = json.dumps(response)
        
        try:
            if self.use_redis and self._redis_client:
                # Redis storage with TTL
                self._redis_client.setex(
                    cache_key,
                    ttl,
                    response_json,
                )
                logger.debug(f"Cached response (Redis): {feature}")
            
            elif self._dynamodb_client:
                # DynamoDB storage with TTL
                expiry_time = int(time.time()) + ttl
                self._dynamodb_client.put_item(
                    TableName=self._dynamodb_table,
                    Item={
                        "cache_key": {"S": cache_key},
                        "feature": {"S": feature},
                        "response": {"S": response_json},
                        "ttl": {"N": str(expiry_time)},
                        "created_at": {"N": str(int(time.time()))},
                    },
                )
                logger.debug(f"Cached response (DynamoDB): {feature}")
        
        except Exception as e:
            logger.warning(f"Cache storage failed: {e}")
    
    def should_cache(self, feature: str) -> bool:
        """
        Determine if a feature's responses should be cached.
        
        Args:
            feature: Feature name
        
        Returns:
            True if responses should be cached
        """
        # Cache these features
        cacheable_features = {
            "policy_simplifier",
            "eligibility_explainer",
            "translation",
        }
        
        # Never cache these (dynamic/time-sensitive)
        non_cacheable_features = {
            "crisis_messenger",
            "appeal_drafter",  # User-specific
        }
        
        if feature in non_cacheable_features:
            return False
        
        return feature in cacheable_features

"""
CivicBridge AI — Precompute Service
Pre-generates AI explanations for common schemes during startup.
Stores results in cache for instant responses.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.domain.eligibility_engine import load_schemes
from app.infrastructure.ai.response_cache import ResponseCache
from app.infrastructure.ai.secure_llm_client import SecureLLMClient

logger = logging.getLogger(__name__)


class PrecomputeService:
    """
    Pre-generates AI explanations for frequently accessed schemes.
    
    Runs during application startup to warm the cache.
    """
    
    def __init__(
        self,
        llm_client: Optional[SecureLLMClient] = None,
        cache: Optional[ResponseCache] = None,
    ):
        self.llm_client = llm_client or SecureLLMClient()
        self.cache = cache or ResponseCache()
    
    async def precompute_top_schemes(
        self,
        top_n: int = 50,
    ) -> Dict[str, Any]:
        """
        Pre-generate explanations for top N schemes.
        
        Args:
            top_n: Number of top schemes to precompute
        
        Returns:
            Dict with precompute statistics
        """
        logger.info(f"Starting precompute for top {top_n} schemes...")
        
        schemes = load_schemes()
        
        # Limit to top_n schemes
        schemes_to_precompute = schemes[:top_n]
        
        success_count = 0
        error_count = 0
        
        for scheme in schemes_to_precompute:
            try:
                # Create a sample eligibility result for this scheme
                sample_result = {
                    "scheme_id": scheme.schemeId,
                    "scheme_name": scheme.name,
                    "eligible": True,
                    "matched": [c.field for c in scheme.eligibilityCriteria],
                    "missing": [],
                    "score": 1.0,
                }
                
                # Generate explanation (will be cached)
                self.llm_client.explain_eligibility(
                    result=sample_result,
                    scheme_id=scheme.schemeId,
                )
                
                success_count += 1
                logger.debug(f"Precomputed: {scheme.schemeId}")
                
            except Exception as e:
                logger.warning(f"Failed to precompute {scheme.schemeId}: {e}")
                error_count += 1
        
        logger.info(
            f"Precompute completed: {success_count} success, {error_count} errors"
        )
        
        return {
            "total_schemes": len(schemes_to_precompute),
            "success_count": success_count,
            "error_count": error_count,
        }
    
    def precompute_policy_simplifications(
        self,
        schemes: Optional[List[Any]] = None,
    ) -> Dict[str, Any]:
        """
        Pre-generate policy simplifications for schemes.
        
        Args:
            schemes: List of schemes to precompute (defaults to all)
        
        Returns:
            Dict with precompute statistics
        """
        if schemes is None:
            schemes = load_schemes()
        
        logger.info(f"Precomputing policy simplifications for {len(schemes)} schemes...")
        
        success_count = 0
        error_count = 0
        
        for scheme in schemes:
            try:
                if not scheme.description:
                    continue
                
                # Generate simplification (will be cached)
                self.llm_client.simplify_policy(
                    policy_text=scheme.description,
                    target_language="en",
                    scheme_id=scheme.schemeId,
                )
                
                success_count += 1
                logger.debug(f"Precomputed policy: {scheme.schemeId}")
                
            except Exception as e:
                logger.warning(f"Failed to precompute policy {scheme.schemeId}: {e}")
                error_count += 1
        
        logger.info(
            f"Policy precompute completed: {success_count} success, {error_count} errors"
        )
        
        return {
            "total_schemes": len(schemes),
            "success_count": success_count,
            "error_count": error_count,
        }

"""
CivicBridge AI — Eligibility Service
Orchestrates: deterministic engine → LLM explanation enrichment.
Optimized with caching for <150ms response time.
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Dict, List, Optional

from app.domain.eligibility_engine import check_eligibility, check_eligibility_all, load_schemes
from app.domain.models import EligibilityExplanation, EligibilityResult, Scheme
from app.infrastructure.ai.secure_llm_client import SecureLLMClient
from app.infrastructure.cache import get_cache

logger = logging.getLogger(__name__)


class EligibilityService:
    """Orchestrates eligibility checking with AI enrichment and caching."""

    def __init__(self, llm_client: Optional[SecureLLMClient] = None):
        self._llm = llm_client or SecureLLMClient()
        self._cache = get_cache()
        self._schemes_cache: Optional[List[Scheme]] = None

    def _get_schemes(self) -> List[Scheme]:
        """Get schemes with in-memory caching."""
        if self._schemes_cache is None:
            self._schemes_cache = load_schemes()
        return self._schemes_cache

    def _hash_profile(self, profile: Dict[str, Any], scheme_id: Optional[str] = None) -> str:
        """Generate hash for profile + scheme combination."""
        profile_str = json.dumps(profile, sort_keys=True)
        if scheme_id:
            profile_str += f":{scheme_id}"
        return hashlib.sha256(profile_str.encode()).hexdigest()[:16]

    async def check_async(
        self,
        user_profile: Dict[str, Any],
        scheme_id: Optional[str] = None,
        skip_ai_enrichment: bool = False,
    ) -> Dict[str, Any]:
        """
        Async eligibility check with caching.
        
        Target: <150ms response time
        
        Args:
            user_profile: User profile data
            scheme_id: Optional scheme ID to check
            skip_ai_enrichment: If True, skip AI explanation for faster response
        """
        # Check cache first
        cache_key_suffix = "_no_ai" if skip_ai_enrichment else ""
        profile_hash = self._hash_profile(user_profile, scheme_id) + cache_key_suffix
        cached = self._cache.get_eligibility(profile_hash)
        if cached:
            logger.debug(f"Cache HIT for eligibility: {profile_hash}")
            return cached

        # Cache miss - compute
        # Skip AI enrichment in async context to avoid event loop issues
        result = self.check(user_profile, scheme_id, skip_ai_enrichment=True)
        
        # Cache result
        self._cache.set_eligibility(profile_hash, result)
        
        return result

    def check(
        self,
        user_profile: Dict[str, Any],
        scheme_id: Optional[str] = None,
        skip_ai_enrichment: bool = False,
    ) -> Dict[str, Any]:
        """
        Check eligibility for a specific scheme or all schemes.

        1. Run deterministic engine
        2. Enrich with LLM explanation (optional)
        3. Return combined result
        
        Args:
            user_profile: User profile data
            scheme_id: Optional scheme ID to check
            skip_ai_enrichment: If True, skip AI explanation for faster response
        """
        schemes = self._get_schemes()

        if scheme_id:
            scheme = next((s for s in schemes if s.schemeId == scheme_id), None)
            if scheme is None:
                return {"error": f"Scheme {scheme_id} not found"}
            result = check_eligibility(user_profile, scheme)
            return self._enrich(result, skip_ai=skip_ai_enrichment)

        # Check all schemes
        results = check_eligibility_all(user_profile, schemes)
        return {
            "results": [self._enrich(r, skip_ai=skip_ai_enrichment) for r in results],
            "total_schemes": len(results),
            "eligible_count": sum(1 for r in results if r.eligible),
        }

    def _enrich(self, result: EligibilityResult, skip_ai: bool = False) -> Dict[str, Any]:
        """
        Add LLM-generated explanation with RAG grounding to eligibility result.
        
        Args:
            result: Eligibility result to enrich
            skip_ai: If True, skip AI enrichment for faster response
        """
        result_dict = result.model_dump()
        
        # Skip AI enrichment if requested (for performance)
        if skip_ai:
            result_dict["explanation"] = {
                "summary": "Eligibility check complete. AI explanation available on request.",
                "ai_enriched": False,
            }
            return result_dict
        
        # Add AI explanation
        try:
            explanation = self._llm.explain_eligibility(
                result_dict, scheme_id=result.scheme_id
            )
            result_dict["explanation"] = explanation
        except Exception as e:
            logger.warning(f"AI enrichment failed: {e}")
            result_dict["explanation"] = {
                "summary": "Eligibility check complete. AI explanation unavailable.",
                "error": str(e),
                "ai_enriched": False,
            }
        
        return result_dict

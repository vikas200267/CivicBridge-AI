"""
CivicBridge AI — Eligibility Service
Orchestrates: deterministic engine → LLM explanation enrichment.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from app.domain.eligibility_engine import check_eligibility, check_eligibility_all, load_schemes
from app.domain.models import EligibilityExplanation, EligibilityResult, Scheme
from app.infrastructure.ai.secure_llm_client import SecureLLMClient

logger = logging.getLogger(__name__)


class EligibilityService:
    """Orchestrates eligibility checking with AI enrichment."""

    def __init__(self, llm_client: Optional[SecureLLMClient] = None):
        self._llm = llm_client or SecureLLMClient()

    def check(
        self,
        user_profile: Dict[str, Any],
        scheme_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Check eligibility for a specific scheme or all schemes.

        1. Run deterministic engine
        2. Enrich with LLM explanation
        3. Return combined result
        """
        schemes = load_schemes()

        if scheme_id:
            scheme = next((s for s in schemes if s.schemeId == scheme_id), None)
            if scheme is None:
                return {"error": f"Scheme {scheme_id} not found"}
            result = check_eligibility(user_profile, scheme)
            return self._enrich(result)

        # Check all schemes
        results = check_eligibility_all(user_profile, schemes)
        return {
            "results": [self._enrich(r) for r in results],
            "total_schemes": len(results),
            "eligible_count": sum(1 for r in results if r.eligible),
        }

    def _enrich(self, result: EligibilityResult) -> Dict[str, Any]:
        """Add LLM-generated explanation to eligibility result."""
        result_dict = result.model_dump()
        explanation = self._llm.explain_eligibility(result_dict)
        result_dict["explanation"] = explanation
        return result_dict

"""
CivicBridge AI — Translation Service
Wraps LLM client's simplify_policy method with RAG context grounding.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from app.infrastructure.ai.secure_llm_client import SecureLLMClient


class TranslationService:
    """Service layer for policy simplification."""

    def __init__(self, llm_client: Optional[SecureLLMClient] = None):
        self._llm = llm_client or SecureLLMClient()

    def simplify(
        self,
        policy_text: str,
        target_language: str = "en",
        scheme_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Simplify policy text using Bedrock Claude with RAG grounding.
        Returns: {simplified_text, key_points[], reading_level, sources?, confidence?}
        Falls back to deterministic message if Bedrock unavailable.
        """
        return self._llm.simplify_policy(
            policy_text, target_language, scheme_id=scheme_id
        )

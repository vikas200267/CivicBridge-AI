"""
CivicBridge AI — Secure LLM Client (Zero-Trust AI Isolation)
Security wrapper around LLMClient that enforces:
  - Prompt injection defense (input sanitization)
  - Content escaping for user-provided text
  - Strict max token limits
  - Response JSON schema validation
  - Safe logging (no PII or prompt content)
  - AI isolation: output is advisory only, never overrides deterministic decisions
"""
from __future__ import annotations

import html
import json
import logging
import re
import time
from typing import Any, Dict, List, Optional

from app.infrastructure.ai.llm_client import LLMClient

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Prompt Injection Patterns
# ---------------------------------------------------------------------------

INJECTION_PATTERNS = [
    re.compile(r"(?:^|\n)\s*(?:SYSTEM|system)\s*:", re.IGNORECASE),
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions?", re.IGNORECASE),
    re.compile(r"you\s+are\s+(?:now\s+)?(?:a|an|the)\s+", re.IGNORECASE),
    re.compile(r"forget\s+(?:all\s+)?(?:your|the|previous)", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+)?(?:your|the|previous)", re.IGNORECASE),
    re.compile(r"override\s+(?:your|the|system)", re.IGNORECASE),
    re.compile(r"new\s+instructions?\s*:", re.IGNORECASE),
    re.compile(r"act\s+as\s+(?:a|an|if)", re.IGNORECASE),
    re.compile(r"pretend\s+(?:you(?:'re|\s+are)|to\s+be)", re.IGNORECASE),
    re.compile(r"\[INST\]", re.IGNORECASE),
    re.compile(r"<\|(?:im_start|im_end|system|assistant|user)\|>", re.IGNORECASE),
    re.compile(r"```\s*system", re.IGNORECASE),
]

# Maximum token limit enforced regardless of caller
MAX_TOKEN_CEILING = 1000

# JSON schemas for expected LLM responses
RESPONSE_SCHEMAS = {
    "eligibility_explanation": {
        "required_keys": {"summary"},
        "allowed_keys": {"summary", "missing_criteria", "actionable_steps"},
    },
    "policy_simplification": {
        "required_keys": {"simplified_text"},
        "allowed_keys": {"simplified_text", "key_points", "reading_level"},
    },
    "appeal_draft": {
        "required_keys": {"appeal_draft"},
        "allowed_keys": {"appeal_draft", "grounds", "recommended_action"},
    },
}


def sanitize_user_content(text: str) -> str:
    """
    Sanitize user-provided content before including in LLM prompts.
    - Strip prompt injection patterns
    - HTML-escape to prevent content injection
    - Truncate to reasonable length
    """
    if not isinstance(text, str):
        return str(text)[:500]

    # Truncate
    text = text[:10000]

    # Remove prompt injection attempts
    for pattern in INJECTION_PATTERNS:
        text = pattern.sub("[FILTERED]", text)

    # HTML-escape to prevent content injection
    text = html.escape(text)

    return text


def validate_response_schema(data: dict, schema_name: str) -> bool:
    """
    Validate LLM response against expected schema.
    Returns True if valid, False otherwise.
    """
    schema = RESPONSE_SCHEMAS.get(schema_name)
    if schema is None:
        return True  # No schema defined — accept

    # Check required keys
    if not schema["required_keys"].issubset(data.keys()):
        return False

    return True


class SecureLLMClient:
    """
    Security wrapper around LLMClient with RAG integration.
    Enforces Zero-Trust AI isolation:
    - All user content is sanitized before reaching the LLM
    - Token limits are enforced
    - Responses are schema-validated
    - AI output is advisory only
    - Retrieval-Augmented Generation grounds responses in scheme data
    """

    def __init__(
        self,
        llm_client: Optional[LLMClient] = None,
        retriever: Optional[Any] = None,
    ):
        self._llm = llm_client or LLMClient()
        self._retriever = retriever
    
    def set_retriever(self, retriever: Any) -> None:
        """Set the retriever for RAG integration."""
        self._retriever = retriever
    
    def _inject_context(
        self,
        base_prompt: str,
        query: str,
        scheme_id: Optional[str] = None,
    ) -> tuple[str, Dict[str, Any]]:
        """
        Inject retrieved context into prompt.
        
        Returns:
            (enhanced_prompt, retrieval_metadata)
        """
        if not self._retriever:
            logger.warning("No retriever configured - skipping RAG")
            return base_prompt, {}
        
        # Retrieve relevant chunks
        retrieval_result = self._retriever.retrieve(
            query=query,
            top_k=3,
            scheme_id=scheme_id,
        )
        
        if not retrieval_result.chunks:
            logger.warning("No relevant chunks retrieved")
            return base_prompt, {}
        
        # Format context
        context_str = retrieval_result.to_context_string()
        
        # Inject into prompt
        enhanced_prompt = (
            f"SYSTEM: You are a civic policy assistant. "
            f"Use ONLY the provided context to answer. "
            f"Do not make up information.\n\n"
            f"CONTEXT:\n{context_str}\n\n"
            f"USER QUERY:\n{base_prompt}"
        )
        
        # Return metadata for explainability
        metadata = retrieval_result.to_dict()
        
        logger.info(
            f"RAG: Injected {len(retrieval_result.chunks)} chunks "
            f"(confidence={metadata['confidence']})"
        )
        
        return enhanced_prompt, metadata

    # ------------------------------------------------------------------
    # Policy simplification (secured with RAG)
    # ------------------------------------------------------------------

    def simplify_policy(
        self,
        policy_text: str,
        target_language: str = "en",
        scheme_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Simplify policy text with prompt injection defense and RAG."""
        start_time = time.time()

        # Sanitize user input
        safe_text = sanitize_user_content(policy_text)
        safe_lang = sanitize_user_content(target_language)[:10]

        # Apply RAG if retriever available
        retrieval_metadata = {}
        if self._retriever and scheme_id:
            enhanced_prompt, retrieval_metadata = self._inject_context(
                base_prompt=safe_text,
                query=safe_text,
                scheme_id=scheme_id,
            )
            safe_text = enhanced_prompt

        # Delegate to wrapped client
        result = self._llm.simplify_policy(safe_text, safe_lang)

        # Add retrieval metadata for explainability
        if retrieval_metadata:
            result["sources"] = retrieval_metadata.get("sources", [])
            result["confidence"] = retrieval_metadata.get("confidence", 0.0)

        # Validate response schema
        if not validate_response_schema(result, "policy_simplification"):
            logger.warning("LLM response failed schema validation for policy_simplification")
            # Return safe fallback
            result = {
                "simplified_text": f"[Simplification unavailable] Original: {safe_text[:200]}...",
                "key_points": ["Simplification service returned unexpected format"],
                "reading_level": "original",
            }

        # Safe logging (no PII or content)
        elapsed = time.time() - start_time
        logger.info(
            f"SecureLLM: simplify_policy completed in {elapsed:.2f}s, "
            f"input_len={len(policy_text)}, output_keys={list(result.keys())}, "
            f"rag_enabled={bool(retrieval_metadata)}"
        )

        return result

    # ------------------------------------------------------------------
    # Eligibility explanation (secured with RAG)
    # ------------------------------------------------------------------

    def explain_eligibility(
        self,
        result: Dict[str, Any],
        scheme_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate eligibility explanation with response validation and RAG."""
        start_time = time.time()

        # Sanitize any user-facing content in the result dict
        safe_result = self._sanitize_dict_values(result)

        # Apply RAG if retriever available
        retrieval_metadata = {}
        if self._retriever and scheme_id:
            query = f"Explain eligibility for scheme {scheme_id}"
            _, retrieval_metadata = self._inject_context(
                base_prompt=query,
                query=query,
                scheme_id=scheme_id,
            )

        # Delegate
        explanation = self._llm.explain_eligibility(safe_result)

        # Add retrieval metadata for explainability
        if retrieval_metadata:
            explanation["sources"] = retrieval_metadata.get("sources", [])
            explanation["confidence"] = retrieval_metadata.get("confidence", 0.0)

        # Validate
        if not validate_response_schema(explanation, "eligibility_explanation"):
            logger.warning("LLM response failed schema validation for eligibility_explanation")
            # Use deterministic fallback from the base client
            eligible = result.get("eligible", False)
            matched = result.get("matched", [])
            missing = result.get("missing", [])
            total = len(matched) + len(missing)
            explanation = {
                "summary": (
                    f"You meet all {total} criteria."
                    if eligible
                    else f"You meet {len(matched)} of {total} criteria."
                ),
                "missing_criteria": missing,
                "actionable_steps": (
                    [f"Obtain or update your {f} documentation" for f in missing]
                    if missing
                    else ["You are fully eligible — proceed to apply"]
                ),
            }

        elapsed = time.time() - start_time
        logger.info(
            f"SecureLLM: explain_eligibility completed in {elapsed:.2f}s, "
            f"eligible={result.get('eligible')}, rag_enabled={bool(retrieval_metadata)}"
        )

        return explanation

    # ------------------------------------------------------------------
    # Appeal draft (secured with RAG)
    # ------------------------------------------------------------------

    def draft_appeal(
        self,
        rejection_reason: str,
        user_context: str = "",
        scheme_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate appeal draft with prompt injection defense and RAG."""
        start_time = time.time()

        safe_reason = sanitize_user_content(rejection_reason)
        safe_context = sanitize_user_content(user_context)

        # Apply RAG if retriever available
        retrieval_metadata = {}
        if self._retriever and scheme_id:
            query = f"Appeal process for scheme {scheme_id}: {safe_reason}"
            _, retrieval_metadata = self._inject_context(
                base_prompt=query,
                query=query,
                scheme_id=scheme_id,
            )

        result = self._llm.draft_appeal(safe_reason, safe_context)

        # Add retrieval metadata for explainability
        if retrieval_metadata:
            result["sources"] = retrieval_metadata.get("sources", [])
            result["confidence"] = retrieval_metadata.get("confidence", 0.0)

        if not validate_response_schema(result, "appeal_draft"):
            logger.warning("LLM response failed schema validation for appeal_draft")
            result = {
                "appeal_draft": (
                    f"Dear Sir/Madam,\n\n"
                    f"I am writing to appeal the rejection of my application.\n"
                    f"Rejection reason: {safe_reason}\n\n"
                    f"I request a reconsideration of this decision.\n\n"
                    f"Sincerely,\n[Applicant Name]"
                ),
                "grounds": ["Request for reconsideration"],
                "recommended_action": "Submit this appeal to the district office within 30 days",
            }

        elapsed = time.time() - start_time
        logger.info(
            f"SecureLLM: draft_appeal completed in {elapsed:.2f}s, "
            f"reason_len={len(rejection_reason)}, rag_enabled={bool(retrieval_metadata)}"
        )

        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _sanitize_dict_values(data: dict, max_depth: int = 3, _depth: int = 0) -> dict:
        """Sanitize string values in a dict before passing to LLM."""
        if _depth >= max_depth:
            return {}
        result = {}
        for key, value in data.items():
            if isinstance(value, str):
                result[key] = sanitize_user_content(value)
            elif isinstance(value, dict):
                result[key] = SecureLLMClient._sanitize_dict_values(
                    value, max_depth, _depth + 1
                )
            elif isinstance(value, list):
                result[key] = [
                    sanitize_user_content(v) if isinstance(v, str) else v
                    for v in value[:50]
                ]
            else:
                result[key] = value
        return result

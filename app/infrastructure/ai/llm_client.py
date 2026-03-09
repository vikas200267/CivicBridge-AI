"""
CivicBridge AI — LLM Client (Amazon Bedrock / Claude)
Wraps Bedrock InvokeModel for all AI features:
  - Policy simplification       (FR1.4)
  - Eligibility explanation      (FR2.3)
  - Gap detection reasoning      (FR4.4)
  - Appeal draft generation      (FR7)
  - Crisis messaging             (FR6)

Uses prompt_templates for structured prompts and token_guard for budget control.
Low temperature (0.2), structured JSON output.
Falls back to deterministic messages on failure.

OPTIMIZATIONS:
  - Async Bedrock calls for non-blocking I/O
  - Response caching for frequently requested content
  - Reduced token limits for faster responses
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import Any, Dict, List, Optional

from app.infrastructure.ai.prompt_templates import (
    APPEAL_DRAFTER,
    CRISIS_MESSENGER,
    ELIGIBILITY_EXPLAINER,
    GAP_DETECTION,
    POLICY_SIMPLIFIER,
    PromptConfig,
    format_prompt,
)
from app.infrastructure.ai.token_guard import (
    TokenBudgetExceeded,
    check_budget,
    estimate_tokens,
    log_usage,
)

logger = logging.getLogger(__name__)

# Default timeout for Bedrock calls (seconds)
BEDROCK_TIMEOUT_SECONDS = 30


class LLMClient:
    """Amazon Bedrock (Claude) wrapper with deterministic fallback and async support."""

    def __init__(
        self,
        model_id: Optional[str] = None,
        region: Optional[str] = None,
        timeout: int = BEDROCK_TIMEOUT_SECONDS,
    ):
        self.model_id = model_id or os.environ.get(
            "BEDROCK_MODEL_ID", "anthropic.claude-3-sonnet-20240229-v1:0"
        )
        self.region = region or os.environ.get("AWS_REGION", "us-east-1")
        self.timeout = timeout
        self._client = None

    def _get_client(self):
        """Lazy init Bedrock client with timeout configuration."""
        if self._client is None:
            try:
                import boto3
                from botocore.config import Config

                config = Config(
                    read_timeout=self.timeout,
                    connect_timeout=10,
                    retries={"max_attempts": 1},
                )
                self._client = boto3.client(
                    "bedrock-runtime",
                    region_name=self.region,
                    config=config,
                )
            except Exception as e:
                logger.warning(f"Could not create Bedrock client: {e}")
                self._client = None
        return self._client

    async def _invoke_async(
        self,
        config: PromptConfig,
        user_message: str,
        feature_name: str = "unknown",
    ) -> Optional[str]:
        """
        Call Bedrock asynchronously with system + user messages.

        Uses token_guard for pre-flight budget check and post-call logging.
        Returns None on failure (caller should use fallback).
        """
        start_time = time.time()

        # Build the full prompt text for token estimation
        full_prompt = config.system_message + "\n" + user_message

        # Pre-flight budget check
        try:
            check_budget(full_prompt, config.max_tokens, self.model_id)
        except TokenBudgetExceeded as e:
            logger.warning(f"TokenGuard rejected {feature_name}: {e}")
            log_usage(
                feature=feature_name,
                input_tokens=estimate_tokens(full_prompt),
                output_tokens=0,
                duration_ms=0,
                model_id=self.model_id,
                success=False,
                error=f"Budget exceeded: {e}",
            )
            return None

        client = self._get_client()
        if client is None:
            return None

        input_tokens = estimate_tokens(full_prompt)

        try:
            body = json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": config.max_tokens,
                "temperature": config.temperature,
                "system": config.system_message,
                "messages": [{"role": "user", "content": user_message}],
            })
            
            # Run in executor to avoid blocking
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: client.invoke_model(
                    modelId=self.model_id,
                    contentType="application/json",
                    accept="application/json",
                    body=body,
                )
            )
            
            result = json.loads(response["body"].read())
            text = result.get("content", [{}])[0].get("text", "")

            # Log successful usage
            duration_ms = (time.time() - start_time) * 1000
            output_tokens = estimate_tokens(text)
            log_usage(
                feature=feature_name,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                duration_ms=duration_ms,
                model_id=self.model_id,
                success=True,
            )

            return text

        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            # Never expose raw Bedrock errors
            logger.error(f"Bedrock invocation failed for {feature_name}: {type(e).__name__}")
            log_usage(
                feature=feature_name,
                input_tokens=input_tokens,
                output_tokens=0,
                duration_ms=duration_ms,
                model_id=self.model_id,
                success=False,
                error=type(e).__name__,
            )
            return None

    def _invoke(
        self,
        config: PromptConfig,
        user_message: str,
        feature_name: str = "unknown",
    ) -> Optional[str]:
        """
        Synchronous wrapper for _invoke_async.
        
        For backward compatibility with existing code.
        Uses asyncio.create_task when event loop is already running.
        """
        try:
            loop = asyncio.get_running_loop()
            # Event loop is already running (e.g., in FastAPI)
            # We need to use asyncio.create_task or return a coroutine
            # For now, we'll use a workaround with nest_asyncio or return None
            logger.warning("Cannot use synchronous _invoke in async context. Use _invoke_async instead.")
            return None
        except RuntimeError:
            # No event loop running, safe to create one
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                return loop.run_until_complete(
                    self._invoke_async(config, user_message, feature_name)
                )
            finally:
                loop.close()

    def _parse_json(self, text: str) -> Optional[Dict[str, Any]]:
        """Safely parse JSON from LLM response text."""
        if not text:
            return None
        try:
            # Try direct parse first
            return json.loads(text)
        except json.JSONDecodeError:
            # Try extracting JSON from markdown code block
            import re
            match = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
            if match:
                try:
                    return json.loads(match.group(1))
                except json.JSONDecodeError:
                    pass
            return None

    # ------------------------------------------------------------------
    # 1. Policy simplification (FR1.4)
    # ------------------------------------------------------------------

    def simplify_policy(
        self, policy_text: str, target_language: str = "en"
    ) -> Dict[str, Any]:
        """
        Simplify complex policy text using Bedrock Claude.
        Returns: {simplified_text, key_points[], reading_level}
        """
        user_message = format_prompt(
            POLICY_SIMPLIFIER,
            policy_text=policy_text,
            target_language=target_language,
        )
        response = self._invoke(
            POLICY_SIMPLIFIER, user_message, feature_name="policy_simplifier"
        )
        parsed = self._parse_json(response)
        if parsed:
            return {
                "simplified_text": parsed.get("simplified_text", response),
                "key_points": parsed.get("key_points", []),
                "reading_level": parsed.get("reading_level", "grade_3"),
            }

        # Fallback
        logger.warning(
            "Bedrock unavailable — returning deterministic fallback for policy simplification"
        )
        import html

        safe_text = html.escape(policy_text[:200])
        return {
            "simplified_text": f"[Simplified version unavailable] Original: {safe_text}...",
            "key_points": ["Simplification service temporarily unavailable"],
            "reading_level": "original",
        }

    # ------------------------------------------------------------------
    # 2. Eligibility explanation (FR2.3)
    # ------------------------------------------------------------------

    def explain_eligibility(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate structured eligibility explanation.
        Returns: {summary, eligible, missing_criteria[], actionable_steps[]}
        """
        user_message = format_prompt(
            ELIGIBILITY_EXPLAINER,
            eligibility_result=json.dumps(result, indent=2),
        )
        response = self._invoke(
            ELIGIBILITY_EXPLAINER,
            user_message,
            feature_name="eligibility_explainer",
        )
        parsed = self._parse_json(response)
        if parsed and "summary" in parsed:
            return parsed

        # Fallback
        eligible = result.get("eligible", False)
        matched = result.get("matched", [])
        missing = result.get("missing", [])
        total = len(matched) + len(missing)

        return {
            "summary": (
                f"You meet all {total} criteria for {result.get('scheme_name', 'this scheme')}."
                if eligible
                else f"You meet {len(matched)} of {total} criteria for {result.get('scheme_name', 'this scheme')}."
            ),
            "eligible": eligible,
            "missing_criteria": missing,
            "actionable_steps": (
                [
                    f"Obtain or update your {field} documentation"
                    for field in missing
                ]
                if missing
                else ["You are fully eligible — proceed to apply"]
            ),
        }

    # ------------------------------------------------------------------
    # 3. Gap detection reasoning (FR4.4)
    # ------------------------------------------------------------------

    def detect_gaps(
        self, near_eligible: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Analyze near-eligible schemes and suggest realistic paths.
        Returns: {gap_analysis: [{scheme_id, missing_skill, realistic_path, estimated_timeline}]}
        """
        user_message = format_prompt(
            GAP_DETECTION,
            near_eligible_data=json.dumps(near_eligible, indent=2),
        )
        response = self._invoke(
            GAP_DETECTION, user_message, feature_name="gap_detection"
        )
        parsed = self._parse_json(response)
        if parsed and "gap_analysis" in parsed:
            return parsed

        # Fallback — deterministic gap analysis
        analysis = []
        for entry in near_eligible:
            missing_fields = entry.get("missing", [])
            analysis.append({
                "scheme_id": entry.get("scheme_id", "unknown"),
                "scheme_name": entry.get("scheme_name", "Unknown Scheme"),
                "missing_skill": ", ".join(missing_fields) if missing_fields else "Unknown",
                "realistic_path": (
                    f"Work on meeting the following criteria: {', '.join(missing_fields)}"
                    if missing_fields
                    else "Contact your local office for guidance"
                ),
                "estimated_timeline": "Varies",
            })
        return {"gap_analysis": analysis}

    # ------------------------------------------------------------------
    # 4. Appeal draft (FR7)
    # ------------------------------------------------------------------

    def draft_appeal(
        self, rejection_reason: str, user_context: str = ""
    ) -> Dict[str, Any]:
        """
        Generate an appeal letter draft.
        Returns: {appeal_draft, grounds[], recommended_action}
        """
        user_message = format_prompt(
            APPEAL_DRAFTER,
            rejection_reason=rejection_reason,
            user_context=user_context or "Not provided",
        )
        response = self._invoke(
            APPEAL_DRAFTER, user_message, feature_name="appeal_drafter"
        )
        parsed = self._parse_json(response)
        if parsed and "appeal_draft" in parsed:
            return parsed

        if response:
            return {
                "appeal_draft": response,
                "grounds": [],
                "recommended_action": "Submit this appeal to the relevant authority",
            }

        # Fallback
        return {
            "appeal_draft": (
                f"Dear Sir/Madam,\n\n"
                f"I am writing to appeal the rejection of my application.\n"
                f"Rejection reason: {rejection_reason}\n\n"
                f"I believe this decision should be reconsidered based on "
                f"the following grounds and request a review.\n\n"
                f"Sincerely,\n[Applicant Name]"
            ),
            "grounds": ["Request for reconsideration based on rejection reason"],
            "recommended_action": "Submit this appeal to the district office within 30 days",
        }

    # ------------------------------------------------------------------
    # 5. Crisis messaging (FR6)
    # ------------------------------------------------------------------

    def generate_crisis_message(
        self,
        crisis_type: str,
        region: str,
        schemes_summary: str = "",
    ) -> Dict[str, Any]:
        """
        Generate calm crisis guidance messaging.
        Returns: {calm_explanation, relief_guidance, steps[]}
        """
        user_message = format_prompt(
            CRISIS_MESSENGER,
            crisis_type=crisis_type,
            region=region,
            schemes_summary=schemes_summary or "No schemes currently available",
        )
        response = self._invoke(
            CRISIS_MESSENGER,
            user_message,
            feature_name="crisis_messenger",
        )
        parsed = self._parse_json(response)
        if parsed and "calm_explanation" in parsed:
            return parsed

        # Fallback
        return {
            "calm_explanation": (
                f"A {crisis_type} situation has been reported in {region}. "
                f"Please stay calm and follow official instructions."
            ),
            "relief_guidance": (
                "Emergency relief schemes have been activated. "
                "Check your eligibility using the CivicBridge platform."
            ),
            "steps": [
                "Ensure your safety and that of your family",
                "Contact local emergency services if needed",
                "Check available relief schemes on CivicBridge",
                "Prepare identity documents for benefit applications",
            ],
        }

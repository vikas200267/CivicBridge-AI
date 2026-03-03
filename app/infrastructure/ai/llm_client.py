"""
CivicBridge AI — LLM Client (Amazon Bedrock / Claude)
Wraps Bedrock InvokeModel for:
  - Policy simplification
  - Eligibility explanation (structured JSON)
  - Appeal draft generation
Low temperature (0.2), structured JSON output.
Falls back to deterministic messages on failure.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class LLMClient:
    """Amazon Bedrock (Claude) wrapper with deterministic fallback."""

    def __init__(
        self,
        model_id: Optional[str] = None,
        region: Optional[str] = None,
    ):
        self.model_id = model_id or os.environ.get(
            "BEDROCK_MODEL_ID", "anthropic.claude-3-sonnet-20240229-v1:0"
        )
        self.region = region or os.environ.get("AWS_REGION", "us-east-1")
        self._client = None

    def _get_client(self):
        """Lazy init Bedrock client."""
        if self._client is None:
            try:
                import boto3
                self._client = boto3.client(
                    "bedrock-runtime", region_name=self.region
                )
            except Exception as e:
                logger.warning(f"Could not create Bedrock client: {e}")
                self._client = None
        return self._client

    def _invoke(self, prompt: str, max_tokens: int = 500) -> Optional[str]:
        """Call Bedrock and return the text response, or None on failure."""
        client = self._get_client()
        if client is None:
            return None

        try:
            body = json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": max_tokens,
                "temperature": 0.2,
                "messages": [{"role": "user", "content": prompt}],
            })
            response = client.invoke_model(
                modelId=self.model_id,
                contentType="application/json",
                accept="application/json",
                body=body,
            )
            result = json.loads(response["body"].read())
            return result.get("content", [{}])[0].get("text", "")
        except Exception as e:
            logger.error(f"Bedrock invocation failed: {e}")
            return None

    # ------------------------------------------------------------------
    # Policy simplification
    # ------------------------------------------------------------------

    def simplify_policy(self, policy_text: str, target_language: str = "en") -> Dict[str, Any]:
        """
        Simplify complex policy text using Bedrock Claude.
        Returns: {simplified_text, key_points[], reading_level}
        """
        prompt = (
            "You are a government policy simplifier. Convert the following policy text "
            "into simple language that a person with grade 3 reading level can understand. "
            f"Target language: {target_language}.\n\n"
            "Return ONLY valid JSON with these fields:\n"
            '- "simplified_text": the simplified version\n'
            '- "key_points": array of 3-5 bullet points\n'
            '- "reading_level": the target reading level (e.g., "grade_3")\n\n'
            f"Policy text:\n{policy_text}"
        )

        response = self._invoke(prompt)
        if response:
            try:
                parsed = json.loads(response)
                return {
                    "simplified_text": parsed.get("simplified_text", response),
                    "key_points": parsed.get("key_points", []),
                    "reading_level": parsed.get("reading_level", "grade_3"),
                }
            except json.JSONDecodeError:
                return {
                    "simplified_text": response,
                    "key_points": [],
                    "reading_level": "grade_3",
                }

        # Fallback
        logger.warning("Bedrock unavailable — returning deterministic fallback for policy simplification")
        import html
        safe_text = html.escape(policy_text[:200])
        return {
            "simplified_text": f"[Simplified version unavailable] Original: {safe_text}...",
            "key_points": ["Simplification service temporarily unavailable"],
            "reading_level": "original",
        }

    # ------------------------------------------------------------------
    # Eligibility explanation
    # ------------------------------------------------------------------

    def explain_eligibility(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate structured eligibility explanation.
        Returns: {summary, missing_criteria[], actionable_steps[]}
        """
        prompt = (
            "You are an eligibility advisor. Based on the following eligibility check result, "
            "provide a clear, simple explanation.\n\n"
            "Return ONLY valid JSON with these fields:\n"
            '- "summary": one sentence summary of eligibility status\n'
            '- "missing_criteria": array of criteria the user does not meet\n'
            '- "actionable_steps": array of specific actions the user can take\n\n'
            f"Eligibility result:\n{json.dumps(result, indent=2)}"
        )

        response = self._invoke(prompt)
        if response:
            try:
                return json.loads(response)
            except json.JSONDecodeError:
                pass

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
            "missing_criteria": missing,
            "actionable_steps": (
                [f"Obtain or update your {field} documentation" for field in missing]
                if missing
                else ["You are fully eligible — proceed to apply"]
            ),
        }

    # ------------------------------------------------------------------
    # Appeal draft
    # ------------------------------------------------------------------

    def draft_appeal(self, rejection_reason: str, user_context: str = "") -> Dict[str, Any]:
        """
        Generate an appeal letter draft.
        Returns: {appeal_draft, grounds[], recommended_action}
        """
        prompt = (
            "You are a legal aid assistant helping a citizen appeal a rejected government application. "
            "Generate a respectful, concise appeal letter.\n\n"
            "Return ONLY valid JSON with these fields:\n"
            '- "appeal_draft": the full appeal letter text\n'
            '- "grounds": array of appeal grounds\n'
            '- "recommended_action": one recommended next step\n\n'
            f"Rejection reason: {rejection_reason}\n"
            f"User context: {user_context or 'Not provided'}"
        )

        response = self._invoke(prompt, max_tokens=800)
        if response:
            try:
                return json.loads(response)
            except json.JSONDecodeError:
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

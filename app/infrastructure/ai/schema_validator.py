"""
CivicBridge AI — Schema Validator
Validates LLM JSON output against expected schemas.
Falls back to deterministic explanations when validation fails.

Security note:
  Malformed or unexpected LLM output MUST NOT propagate to the user.
  This module acts as a firewall between LLM output and the API layer.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Schema definitions
# ---------------------------------------------------------------------------

class OutputSchema:
    """Schema definition for a single LLM output type."""

    def __init__(
        self,
        name: str,
        required_keys: Set[str],
        allowed_keys: Set[str],
        field_types: Optional[Dict[str, type]] = None,
    ):
        self.name = name
        self.required_keys = required_keys
        self.allowed_keys = allowed_keys
        self.field_types = field_types or {}


SCHEMAS: Dict[str, OutputSchema] = {
    "policy_simplification": OutputSchema(
        name="policy_simplification",
        required_keys={"simplified_text"},
        allowed_keys={"simplified_text", "key_points", "reading_level", "sources", "confidence"},
        field_types={
            "simplified_text": str,
            "key_points": list,
            "reading_level": str,
            "sources": list,
            "confidence": float,
        },
    ),
    "eligibility_explanation": OutputSchema(
        name="eligibility_explanation",
        required_keys={"summary"},
        allowed_keys={"summary", "eligible", "missing_criteria", "actionable_steps", "sources", "confidence"},
        field_types={
            "summary": str,
            "missing_criteria": list,
            "actionable_steps": list,
            "sources": list,
            "confidence": float,
        },
    ),
    "gap_detection": OutputSchema(
        name="gap_detection",
        required_keys={"gap_analysis"},
        allowed_keys={"gap_analysis"},
        field_types={
            "gap_analysis": list,
        },
    ),
    "appeal_draft": OutputSchema(
        name="appeal_draft",
        required_keys={"appeal_draft"},
        allowed_keys={"appeal_draft", "grounds", "recommended_action", "sources", "confidence"},
        field_types={
            "appeal_draft": str,
            "grounds": list,
            "recommended_action": str,
            "sources": list,
            "confidence": float,
        },
    ),
    "crisis_message": OutputSchema(
        name="crisis_message",
        required_keys={"calm_explanation", "relief_guidance", "steps"},
        allowed_keys={"calm_explanation", "relief_guidance", "steps"},
        field_types={
            "calm_explanation": str,
            "relief_guidance": str,
            "steps": list,
        },
    ),
}


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_response(
    data: Any,
    schema_name: str,
) -> Tuple[bool, List[str]]:
    """
    Validate LLM response against the expected schema.

    Returns:
        (is_valid, list_of_error_messages)
    """
    errors: List[str] = []

    if not isinstance(data, dict):
        return False, [f"Expected dict, got {type(data).__name__}"]

    schema = SCHEMAS.get(schema_name)
    if schema is None:
        # No schema registered — accept by default
        return True, []

    # Check required keys
    missing = schema.required_keys - data.keys()
    if missing:
        errors.append(f"Missing required keys: {missing}")

    # Check field types for present keys
    for key, expected_type in schema.field_types.items():
        if key in data and not isinstance(data[key], expected_type):
            errors.append(
                f"Key '{key}' expected {expected_type.__name__}, "
                f"got {type(data[key]).__name__}"
            )

    is_valid = len(errors) == 0

    if not is_valid:
        logger.warning(
            f"Schema validation failed for '{schema_name}': {errors}"
        )

    return is_valid, errors


# ---------------------------------------------------------------------------
# Deterministic fallback builders
# ---------------------------------------------------------------------------

def build_fallback(schema_name: str, context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build a deterministic fallback response when LLM output is invalid.

    Args:
        schema_name: which schema the fallback is for
        context:     dict of values from the deterministic engine to populate

    Returns:
        A safe, schema-conforming dict.
    """
    builders = {
        "policy_simplification": _fallback_policy,
        "eligibility_explanation": _fallback_eligibility,
        "gap_detection": _fallback_gap,
        "appeal_draft": _fallback_appeal,
        "crisis_message": _fallback_crisis,
    }
    builder = builders.get(schema_name)
    if builder is None:
        return {"error": "Fallback not available"}
    return builder(context)


def _fallback_policy(ctx: Dict[str, Any]) -> Dict[str, Any]:
    original = ctx.get("policy_text", "")[:200]
    return {
        "simplified_text": (
            f"[Simplification unavailable] Original: {original}..."
        ),
        "key_points": ["AI simplification service temporarily unavailable"],
        "reading_level": "original",
    }


def _fallback_eligibility(ctx: Dict[str, Any]) -> Dict[str, Any]:
    eligible = ctx.get("eligible", False)
    matched = ctx.get("matched", [])
    missing = ctx.get("missing", [])
    total = len(matched) + len(missing)
    scheme_name = ctx.get("scheme_name", "this scheme")
    return {
        "summary": (
            f"You meet all {total} criteria for {scheme_name}."
            if eligible
            else f"You meet {len(matched)} of {total} criteria for {scheme_name}."
        ),
        "eligible": eligible,
        "missing_criteria": missing,
        "actionable_steps": (
            [f"Obtain or update your {f} documentation" for f in missing]
            if missing
            else ["You are fully eligible — proceed to apply"]
        ),
    }


def _fallback_gap(ctx: Dict[str, Any]) -> Dict[str, Any]:
    near_eligible = ctx.get("near_eligible", [])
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


def _fallback_appeal(ctx: Dict[str, Any]) -> Dict[str, Any]:
    reason = ctx.get("rejection_reason", "the stated reason")
    return {
        "appeal_draft": (
            f"Dear Sir/Madam,\n\n"
            f"I am writing to appeal the rejection of my application.\n"
            f"Rejection reason: {reason}\n\n"
            f"I request a reconsideration of this decision.\n\n"
            f"Sincerely,\n[Applicant Name]"
        ),
        "grounds": ["Request for reconsideration"],
        "recommended_action": "Submit this appeal to the district office within 30 days",
    }


def _fallback_crisis(ctx: Dict[str, Any]) -> Dict[str, Any]:
    crisis_type = ctx.get("crisis_type", "emergency")
    region = ctx.get("region", "your area")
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

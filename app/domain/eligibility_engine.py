"""
CivicBridge AI — Eligibility Engine
Deterministic rule evaluator: loads schemes from data/schemes.json,
evaluates each criterion (eq/gt/lt/in) against a user profile.
Pure domain logic — no I/O, no AWS calls.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from app.domain.models import (
    EligibilityCriterion,
    EligibilityResult,
    Scheme,
    CriterionOperator,
)

# ---------------------------------------------------------------------------
# Scheme loader
# ---------------------------------------------------------------------------

_SCHEMES_CACHE: Optional[List[Scheme]] = None


def load_schemes(path: Optional[str] = None) -> List[Scheme]:
    """Load schemes from JSON file. Caches after first load."""
    global _SCHEMES_CACHE
    if _SCHEMES_CACHE is not None:
        return _SCHEMES_CACHE
    if path is None:
        path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
            "data",
            "schemes.json",
        )
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    _SCHEMES_CACHE = [Scheme(**s) for s in raw]
    return _SCHEMES_CACHE


def reset_cache() -> None:
    """Reset the scheme cache (useful for testing)."""
    global _SCHEMES_CACHE
    _SCHEMES_CACHE = None


# ---------------------------------------------------------------------------
# Criterion evaluation
# ---------------------------------------------------------------------------


def _evaluate_criterion(criterion: EligibilityCriterion, profile: Dict[str, Any]) -> bool:
    """Evaluate a single eligibility criterion against a flat user profile dict."""
    field = criterion.field
    op = criterion.operator
    value = criterion.value
    user_value = profile.get(field)

    if user_value is None:
        return False

    try:
        if op == CriterionOperator.EQ:
            return user_value == value
        if op == CriterionOperator.GT:
            return float(user_value) > float(value)
        if op == CriterionOperator.LT:
            return float(user_value) < float(value)
        if op == CriterionOperator.IN:
            return user_value in value
    except (ValueError, TypeError):
        # Non-numeric values in numeric comparisons → treat as not met
        return False
    return False


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def check_eligibility(
    profile: Dict[str, Any],
    scheme: Scheme,
) -> EligibilityResult:
    """
    Evaluate a user profile against a single scheme's criteria.

    Returns EligibilityResult with:
    - eligible: True if ALL criteria are met
    - matched: list of field names that passed
    - missing: list of field names that failed
    """
    matched: List[str] = []
    missing: List[str] = []

    for criterion in scheme.eligibilityCriteria:
        if _evaluate_criterion(criterion, profile):
            matched.append(criterion.field)
        else:
            missing.append(criterion.field)

    return EligibilityResult(
        eligible=len(missing) == 0,
        scheme_id=scheme.schemeId,
        scheme_name=scheme.name,
        matched=matched,
        missing=missing,
    )


def check_eligibility_all(
    profile: Dict[str, Any],
    schemes: Optional[List[Scheme]] = None,
) -> List[EligibilityResult]:
    """Evaluate a user profile against all loaded schemes."""
    if schemes is None:
        schemes = load_schemes()
    return [check_eligibility(profile, scheme) for scheme in schemes]

"""
CivicBridge AI — Opportunity Radar
Scores all schemes against a user profile.
Returns eligible (100% match) and near-eligible (above threshold) lists.
Pure domain logic — no I/O, no AWS calls.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.domain.eligibility_engine import _evaluate_criterion, load_schemes
from app.domain.models import OpportunityEntry, OpportunityResult, Scheme


def compute_all_schemes(
    profile: Dict[str, Any],
    schemes: Optional[List[Scheme]] = None,
    near_threshold: float = 0.5,
    prioritize_emergency: bool = False,
) -> Dict[str, List[OpportunityEntry]]:
    """
    Compute opportunities for all schemes and categorize them.
    
    Returns:
        {
            "eligible": [...],
            "near_eligible": [...],
            "ineligible": [...]
        }
    
    Pure logic - no database calls, no AI calls.
    Gap score computation is deterministic.
    """
    if schemes is None:
        schemes = load_schemes()

    eligible: List[OpportunityEntry] = []
    near_eligible: List[OpportunityEntry] = []
    ineligible: List[OpportunityEntry] = []

    # If prioritizing emergency, filter to emergency schemes first
    if prioritize_emergency:
        schemes = [s for s in schemes if s.category == "emergency"]

    for scheme in schemes:
        criteria = scheme.eligibilityCriteria
        total = len(criteria)
        
        if total == 0:
            eligible.append(
                OpportunityEntry(
                    scheme_id=scheme.schemeId,
                    scheme_name=scheme.name,
                    gap_score=1.0,
                    missing=[],
                )
            )
            continue

        met = sum(1 for c in criteria if _evaluate_criterion(c, profile))
        gap_score = round(met / total, 2)
        missing = [
            c.field for c in criteria if not _evaluate_criterion(c, profile)
        ]

        entry = OpportunityEntry(
            scheme_id=scheme.schemeId,
            scheme_name=scheme.name,
            gap_score=gap_score,
            missing=missing,
        )

        if gap_score == 1.0:
            eligible.append(entry)
        elif gap_score >= near_threshold:
            near_eligible.append(entry)
        else:
            ineligible.append(entry)

    # Sort near_eligible by gap_score descending
    near_eligible.sort(key=lambda e: e.gap_score, reverse=True)
    
    # Sort ineligible by gap_score descending (closest to eligible first)
    ineligible.sort(key=lambda e: e.gap_score, reverse=True)

    return {
        "eligible": eligible,
        "near_eligible": near_eligible,
        "ineligible": ineligible,
    }


def suggest_opportunities(
    profile: Dict[str, Any],
    schemes: Optional[List[Scheme]] = None,
    near_threshold: float = 0.5,
) -> OpportunityResult:
    """
    Score every scheme and bucket into eligible / near-eligible.

    gap_score = criteria_met / total_criteria
    - 1.0 → eligible
    - >= near_threshold → near_eligible
    - < near_threshold → excluded

    Near-eligible list is sorted by gap_score descending.
    
    Legacy function - maintained for backward compatibility.
    Use compute_all_schemes for event-driven recomputation.
    """
    result = compute_all_schemes(profile, schemes, near_threshold)
    return OpportunityResult(
        eligible=result["eligible"],
        near_eligible=result["near_eligible"]
    )

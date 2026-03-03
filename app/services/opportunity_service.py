"""
CivicBridge AI — Opportunity Service
Wraps opportunity radar domain logic.
Supports event-driven recomputation and caching.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from app.domain.opportunity_radar import suggest_opportunities, compute_all_schemes
from app.domain.models import OpportunityResult
from app.infrastructure.db.repository import Repository
from app.infrastructure.events.event_bus import EventBus

logger = logging.getLogger(__name__)


class OpportunityService:
    """Service layer for opportunity discovery."""

    def __init__(
        self,
        repository: Optional[Repository] = None,
        event_bus: Optional[EventBus] = None,
    ):
        self.repository = repository
        self.event_bus = event_bus

    def suggest(self, user_profile: Dict[str, Any]) -> Dict[str, Any]:
        """
        Find eligible and near-eligible opportunities for a user profile.
        Returns structured result with gap scores.
        
        Legacy method - maintained for backward compatibility.
        """
        result: OpportunityResult = suggest_opportunities(user_profile)
        return result.model_dump()

    def recompute_for_user(
        self,
        user_id: str,
        user_profile: Dict[str, Any],
        prioritize_emergency: bool = False,
    ) -> Dict[str, Any]:
        """
        Recompute opportunities for a user and store results in cache.
        
        Flow:
        1. Call domain compute_all_schemes with user profile
        2. Store results in user_opportunity_cache table
        3. Publish OPPORTUNITY_RECOMPUTED event
        
        Args:
            user_id: User identifier
            user_profile: User profile data for eligibility computation
            prioritize_emergency: If True, only compute emergency schemes
        
        Returns:
            Dict with eligible_count, near_eligible_count, computed_at
        """
        logger.info(f"Recomputing opportunities for user {user_id}")
        
        # Call domain logic (pure, deterministic)
        results = compute_all_schemes(
            profile=user_profile,
            prioritize_emergency=prioritize_emergency,
        )
        
        # Convert OpportunityEntry objects to dicts for storage
        serialized_results = {
            "eligible": [e.model_dump() for e in results["eligible"]],
            "near_eligible": [e.model_dump() for e in results["near_eligible"]],
            "ineligible": [e.model_dump() for e in results["ineligible"]],
        }
        
        # Store in cache
        if self.repository:
            self.repository.save_user_opportunities(user_id, serialized_results)
            logger.info(f"Saved opportunity cache for user {user_id}")
        
        # Publish event
        if self.event_bus:
            self.event_bus.publish(
                "OPPORTUNITY_RECOMPUTED",
                {
                    "user_id": user_id,
                    "eligible_count": len(results["eligible"]),
                    "near_eligible_count": len(results["near_eligible"]),
                    "prioritize_emergency": prioritize_emergency,
                },
                origin="opportunity_service",
            )
            logger.info(f"Published OPPORTUNITY_RECOMPUTED event for user {user_id}")
        
        return {
            "user_id": user_id,
            "eligible_count": len(results["eligible"]),
            "near_eligible_count": len(results["near_eligible"]),
            "ineligible_count": len(results["ineligible"]),
        }

    def get_cached_opportunities(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached opportunity results for a user.
        
        Returns last recomputed results without triggering recomputation.
        This ensures separation of compute layer and read layer.
        
        Returns:
            Dict with eligible, near_eligible, ineligible, computed_at
            or None if no cached results exist
        """
        if not self.repository:
            return None
        
        return self.repository.get_user_opportunities(user_id)

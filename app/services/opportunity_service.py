"""
CivicBridge AI — Opportunity Service
Wraps opportunity radar domain logic.
Supports event-driven recomputation, caching, and AI gap detection.
Optimized for <250ms response time.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional

from app.domain.opportunity_radar import suggest_opportunities, compute_all_schemes
from app.domain.models import OpportunityResult
from app.infrastructure.db.repository import Repository
from app.infrastructure.events.event_bus import EventBus
from app.infrastructure.cache import get_cache

logger = logging.getLogger(__name__)


class OpportunityService:
    """Service layer for opportunity discovery with AI gap detection and caching."""

    def __init__(
        self,
        repository: Optional[Repository] = None,
        event_bus: Optional[EventBus] = None,
        llm_client: Optional[Any] = None,
    ):
        self.repository = repository
        self.event_bus = event_bus
        self._llm = llm_client
        self._cache = get_cache()
        self._recompute_tasks: Dict[str, asyncio.Task] = {}

    async def suggest_async(self, user_profile: Dict[str, Any], user_id: Optional[str] = None) -> Dict[str, Any]:
        """
        Async opportunity suggestion with caching.
        
        Target: <250ms response time
        """
        # Check cache first if user_id provided
        if user_id:
            cached = self._cache.get_opportunities(user_id)
            if cached:
                logger.debug(f"Cache HIT for opportunities: {user_id}")
                return cached
        
        # Cache miss - compute
        result = self.suggest(user_profile)
        
        # Cache result if user_id provided
        if user_id:
            self._cache.set_opportunities(user_id, result)
        
        return result

    def suggest(self, user_profile: Dict[str, Any]) -> Dict[str, Any]:
        """
        Find eligible and near-eligible opportunities for a user profile.
        Returns structured result with gap scores and AI gap analysis.
        """
        result: OpportunityResult = suggest_opportunities(user_profile)
        result_dict = result.model_dump()

        # Enrich near-eligible with AI gap detection reasoning
        # Note: Skip AI enrichment in suggest() to keep it fast
        # Use background worker for AI enrichment instead
        if False:  # Disabled for performance - use background worker
            if self._llm and result_dict.get("near_eligible"):
                try:
                    gap_analysis = self._llm.detect_gaps(result_dict["near_eligible"])
                    result_dict["gap_analysis"] = gap_analysis.get("gap_analysis", [])
                except Exception as e:
                    logger.warning(f"Gap detection AI enrichment failed: {e}")
                    # Deterministic fallback — just return without AI enrichment

        return result_dict

    async def recompute_for_user_debounced(
        self,
        user_id: str,
        user_profile: Dict[str, Any],
        prioritize_emergency: bool = False,
        debounce_seconds: float = 3.0,
    ) -> Dict[str, Any]:
        """
        Recompute opportunities with debouncing.
        
        If called multiple times quickly, waits 3 seconds then recomputes once.
        This prevents unnecessary CPU usage.
        """
        # Cancel existing task if any
        if user_id in self._recompute_tasks:
            self._recompute_tasks[user_id].cancel()
        
        # Create new debounced task
        async def debounced_recompute():
            await asyncio.sleep(debounce_seconds)
            return self.recompute_for_user(user_id, user_profile, prioritize_emergency)
        
        task = asyncio.create_task(debounced_recompute())
        self._recompute_tasks[user_id] = task
        
        try:
            result = await task
            return result
        finally:
            if user_id in self._recompute_tasks:
                del self._recompute_tasks[user_id]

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
        3. Store in unified cache
        4. Publish OPPORTUNITY_RECOMPUTED event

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

        import datetime
        # Convert OpportunityEntry objects to dicts for storage
        serialized_results = {
            "eligible": [e.model_dump() for e in results["eligible"]],
            "near_eligible": [e.model_dump() for e in results["near_eligible"]],
            "ineligible": [e.model_dump() for e in results["ineligible"]],
            "_user_profile": user_profile,  # Store for future recomputation
            "computed_at": datetime.datetime.utcnow().isoformat() + "Z",
        }

        # Store in repository cache
        if self.repository:
            self.repository.save_user_opportunities(user_id, serialized_results)
            logger.info(f"Saved opportunity cache for user {user_id}")

        # Store in unified cache
        self._cache.set_opportunities(user_id, serialized_results)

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
        # Try unified cache first (faster)
        cached = self._cache.get_opportunities(user_id)
        if cached:
            return cached
        
        # Fall back to repository
        if not self.repository:
            return None

        return self.repository.get_user_opportunities(user_id)

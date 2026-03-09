"""
CivicBridge AI — Crisis Service
Activates/deactivates crisis mode, returns affected schemes.
Integrates AI-generated crisis messaging for citizen guidance (FR6).
"""
from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from app.domain.crisis import CrisisManager
from app.infrastructure.events.event_bus import get_event_bus

logger = logging.getLogger(__name__)

# Singleton crisis manager
_crisis_manager = CrisisManager()


class CrisisService:
    """Service layer for crisis mode management with AI messaging."""

    def __init__(self, llm_client: Optional[Any] = None, repository: Optional[Any] = None):
        self._manager = _crisis_manager
        self._event_bus = get_event_bus()
        self._llm = llm_client
        self._repository = repository

    def activate(self, region: str, crisis_type: str) -> Dict[str, Any]:
        """Activate crisis mode, return priority schemes and AI crisis guidance."""
        result = self._manager.activate(region, crisis_type)
        result_dict = result.model_dump()

        self._event_bus.publish("CRISIS_ACTIVATED", {
            "region": region,
            "crisis_type": crisis_type,
            "_repository": self._repository,
            "_event_bus": self._event_bus,
        })

        # Generate AI crisis guidance
        if self._llm:
            try:
                schemes_summary = "\n".join(
                    f"- {s.get('name', 'Unknown')}: {s.get('description', '')[:100]}"
                    for s in result_dict.get("priority_schemes", [])
                )
                guidance = self._llm.generate_crisis_message(
                    crisis_type=crisis_type,
                    region=region,
                    schemes_summary=schemes_summary or "Emergency schemes available",
                )
                result_dict["crisis_guidance"] = guidance
            except Exception as e:
                logger.warning(f"Crisis messaging AI enrichment failed: {e}")
                # Fallback — return result without AI guidance

        return result_dict

    def deactivate(self) -> Dict[str, Any]:
        """Deactivate crisis mode."""
        result = self._manager.deactivate()
        self._event_bus.publish("CRISIS_DEACTIVATED", {
            "region": self._manager._region or "unknown",
        })
        return result.model_dump()

    @property
    def is_active(self) -> bool:
        return self._manager.is_active

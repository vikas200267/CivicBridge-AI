"""
CivicBridge AI — Crisis Service
Activates/deactivates crisis mode, returns affected schemes.
"""
from __future__ import annotations

from typing import Any, Dict

from app.domain.crisis import CrisisManager
from app.infrastructure.events.event_bus import get_event_bus


# Singleton crisis manager
_crisis_manager = CrisisManager()


class CrisisService:
    """Service layer for crisis mode management."""

    def __init__(self):
        self._manager = _crisis_manager
        self._event_bus = get_event_bus()

    def activate(self, region: str, crisis_type: str) -> Dict[str, Any]:
        """Activate crisis mode and return priority schemes."""
        result = self._manager.activate(region, crisis_type)
        self._event_bus.publish("CRISIS_ACTIVATED", {
            "region": region,
            "crisis_type": crisis_type,
        })
        return result.model_dump()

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

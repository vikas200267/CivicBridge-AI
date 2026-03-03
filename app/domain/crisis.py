"""
CivicBridge AI — Crisis Manager
Toggles crisis mode and filters schemes to emergency/welfare categories.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from app.domain.eligibility_engine import load_schemes
from app.domain.models import CrisisResult, Scheme, SchemeCategory


class CrisisManager:
    """Manages crisis mode state and filters schemes for emergency response."""

    def __init__(self):
        self._active = False
        self._region: str = ""
        self._crisis_type: str = ""

    @property
    def is_active(self) -> bool:
        return self._active

    def activate(
        self,
        region: str,
        crisis_type: str,
        schemes: Optional[List[Scheme]] = None,
    ) -> CrisisResult:
        """Activate crisis mode and return priority emergency schemes."""
        self._active = True
        self._region = region
        self._crisis_type = crisis_type

        if schemes is None:
            schemes = load_schemes()

        priority = [
            s for s in schemes
            if s.category in (SchemeCategory.EMERGENCY, SchemeCategory.WELFARE)
        ]

        return CrisisResult(
            crisis_active=True,
            region=region,
            crisis_type=crisis_type,
            priority_schemes=[
                {"scheme_id": s.schemeId, "name": s.name, "category": s.category.value}
                for s in priority
            ],
        )

    def deactivate(self) -> CrisisResult:
        """Deactivate crisis mode."""
        self._active = False
        return CrisisResult(
            crisis_active=False,
            region=self._region,
            crisis_type=self._crisis_type,
            priority_schemes=[],
        )

    def get_priority_schemes(
        self, schemes: Optional[List[Scheme]] = None
    ) -> List[Scheme]:
        """Return emergency/welfare schemes when crisis is active."""
        if not self._active:
            return []
        if schemes is None:
            schemes = load_schemes()
        return [
            s for s in schemes
            if s.category in (SchemeCategory.EMERGENCY, SchemeCategory.WELFARE)
        ]

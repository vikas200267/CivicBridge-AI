"""
CivicBridge AI — Consent Logger
Records every data-access consent to the database.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from app.infrastructure.db.repository import Repository

logger = logging.getLogger(__name__)


class ConsentLogger:
    """Logs consent records to the repository."""

    def __init__(self, repository: Repository):
        self._repo = repository

    def log_consent(
        self,
        user_id: str,
        purpose: str,
        granted: bool = True,
        timestamp: Optional[str] = None,
    ) -> dict:
        """
        Record a consent action.

        Args:
            user_id: The user granting/denying consent
            purpose: What the consent is for (e.g., 'eligibility_check', 'application_create')
            granted: Whether consent was granted
            timestamp: ISO timestamp (auto-generated if not provided)

        Returns:
            The consent record that was saved.
        """
        if timestamp is None:
            timestamp = datetime.now(timezone.utc).isoformat()

        record = {
            "user_id": user_id,
            "purpose": purpose,
            "granted": granted,
            "timestamp": timestamp,
        }

        self._repo.save_consent(record)
        logger.info(
            f"[CONSENT] user={user_id} purpose={purpose} "
            f"granted={granted} at {timestamp}"
        )
        return record

    def get_user_consents(self, user_id: str) -> list:
        """Retrieve all consent records for a user."""
        return self._repo.get_consents(user_id)

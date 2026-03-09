"""
CivicBridge AI — Application Service
Create applications, track status, drive state machine, generate appeals.
"""
from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, Optional

from app.domain.models import Application, ApplicationStatus, TimelineEntry
from app.domain.state_machine import ApplicationStateMachine, InvalidTransitionError
from app.infrastructure.ai.secure_llm_client import SecureLLMClient
from app.infrastructure.db.repository import Repository
from app.infrastructure.events.event_bus import get_event_bus

logger = logging.getLogger(__name__)


class ApplicationService:
    """Manages application lifecycle."""

    def __init__(
        self,
        repository: Repository,
        llm_client: Optional[SecureLLMClient] = None,
    ):
        self._repo = repository
        self._llm = llm_client or SecureLLMClient()
        self._event_bus = get_event_bus()

    def create(
        self,
        user_id: str,
        scheme_id: str,
        form_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Create a new application in draft status and fire APPLICATION_CREATED event."""
        app = Application(
            user_id=user_id,
            scheme_id=scheme_id,
            form_data=form_data or {},
            timeline=[
                TimelineEntry(
                    status="draft",
                    timestamp=datetime.utcnow().isoformat(),
                    notes="Application created",
                )
            ],
        )

        app_dict = app.model_dump()
        self._repo.save_application(app_dict)

        # Fire event
        self._event_bus.publish("APPLICATION_CREATED", {
            "application_id": app.application_id,
            "user_id": user_id,
            "scheme_id": scheme_id,
            "_repository": self._repo,
        })

        logger.info(f"Application {app.application_id} created for user {user_id}")
        return {"application_id": app.application_id, "status": "draft"}

    def get_status(self, application_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve application status and timeline."""
        return self._repo.get_application(application_id)

    def transition(
        self,
        application_id: str,
        new_status: str,
        notes: str = "",
    ) -> Dict[str, Any]:
        """Transition application to a new status."""
        app = self._repo.get_application(application_id)
        if app is None:
            raise ValueError(f"Application {application_id} not found")

        current = ApplicationStatus(app["status"])
        target = ApplicationStatus(new_status)

        sm = ApplicationStateMachine(current)
        sm.transition(target)  # raises InvalidTransitionError if invalid

        # Update
        timeline = app.get("timeline", [])
        timeline.append({
            "status": new_status,
            "timestamp": datetime.utcnow().isoformat(),
            "notes": notes,
        })

        self._repo.update_application(application_id, {
            "status": new_status,
            "timeline": timeline,
        })

        self._event_bus.publish("APPLICATION_STATUS_CHANGED", {
            "application_id": application_id,
            "old_status": current.value,
            "new_status": new_status,
            "_repository": self._repo,
        })

        return {"application_id": application_id, "status": new_status}

    def generate_appeal(
        self,
        application_id: str,
        rejection_reason: str,
        user_context: str = "",
        scheme_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Generate an appeal draft using LLM with RAG grounding."""
        # Look up the application's scheme_id if not provided
        if not scheme_id:
            app = self._repo.get_application(application_id)
            if app:
                scheme_id = app.get("scheme_id")

        return self._llm.draft_appeal(
            rejection_reason, user_context, scheme_id=scheme_id
        )

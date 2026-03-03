"""
CivicBridge AI — Application State Machine (Zero-Trust Hardened)
Validates allowed transitions per requirements.md:
  draft → submitted → under_review → approved | rejected → appealed → under_review

Security enhancements:
  - Ownership validation before status change
  - Duplicate submission prevention
  - Appeal replay protection (max 3 attempts)
  - Tamper-evident hash chain for application records
  - Transition audit logging
"""
from __future__ import annotations

import hashlib
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from app.domain.models import ApplicationStatus

logger = logging.getLogger(__name__)

# Maximum appeals allowed per application
MAX_APPEAL_ATTEMPTS = 3


class InvalidTransitionError(Exception):
    """Raised when an application state transition is not allowed."""
    pass


class OwnershipError(Exception):
    """Raised when actor does not own the application."""
    pass


class DuplicateSubmissionError(Exception):
    """Raised when a duplicate submission is detected."""
    pass


class AppealLimitError(Exception):
    """Raised when appeal attempts are exhausted."""
    pass


# Allowed transitions map
ALLOWED_TRANSITIONS = {
    ApplicationStatus.DRAFT: [ApplicationStatus.SUBMITTED],
    ApplicationStatus.SUBMITTED: [ApplicationStatus.UNDER_REVIEW],
    ApplicationStatus.UNDER_REVIEW: [ApplicationStatus.APPROVED, ApplicationStatus.REJECTED],
    ApplicationStatus.APPROVED: [],
    ApplicationStatus.REJECTED: [ApplicationStatus.APPEALED],
    ApplicationStatus.APPEALED: [ApplicationStatus.UNDER_REVIEW],
}


def compute_record_hash(
    app_id: str,
    status: str,
    timestamp: str,
    previous_hash: str = "GENESIS",
) -> str:
    """
    Compute tamper-evident hash for an application state record.
    Creates a hash chain: each hash depends on the previous one.
    """
    payload = f"{previous_hash}:{app_id}:{status}:{timestamp}"
    return hashlib.sha256(payload.encode()).hexdigest()


class ApplicationStateMachine:
    """Manages application lifecycle with validated transitions and security controls."""

    def __init__(self, initial_status: ApplicationStatus = ApplicationStatus.DRAFT):
        if initial_status not in ALLOWED_TRANSITIONS:
            raise ValueError(f"Unknown status: {initial_status}")
        self.status = initial_status
        self.history: list[ApplicationStatus] = [initial_status]
        self._appeal_count = 0
        self._hash_chain = "GENESIS"
        self._owner_id: Optional[str] = None

    def set_owner(self, user_id: str) -> None:
        """Set the application owner for ownership validation."""
        self._owner_id = user_id

    def set_appeal_count(self, count: int) -> None:
        """Set the current appeal count (loaded from persistence)."""
        self._appeal_count = count

    def set_hash_chain(self, last_hash: str) -> None:
        """Set the last hash in the chain (loaded from persistence)."""
        self._hash_chain = last_hash

    def validate_ownership(self, actor_user_id: str) -> None:
        """
        Validate that the actor owns the application.
        Admin/system actors bypass ownership checks.
        """
        if self._owner_id is None:
            return  # No owner set — allow (backwards compatibility)
        if actor_user_id in {"system", "admin"}:
            return  # System/admin bypass
        if actor_user_id != self._owner_id:
            raise OwnershipError(
                f"User '{actor_user_id}' does not own this application "
                f"(owner: '{self._owner_id}')"
            )

    def transition(
        self,
        new_status: ApplicationStatus,
        actor_user_id: Optional[str] = None,
        app_id: str = "",
    ) -> ApplicationStatus:
        """
        Transition to a new status with security validation.
        
        Checks:
        1. Transition is allowed per state machine rules
        2. Actor owns the application (if ownership set)
        3. Appeal count not exceeded
        4. Computes tamper-evident hash chain entry
        
        Raises InvalidTransitionError, OwnershipError, or AppealLimitError.
        """
        # Ownership check
        if actor_user_id:
            self.validate_ownership(actor_user_id)

        # Transition validation
        allowed = ALLOWED_TRANSITIONS.get(self.status, [])
        if new_status not in allowed:
            raise InvalidTransitionError(
                f"Cannot transition from '{self.status.value}' to '{new_status.value}'. "
                f"Allowed: {[s.value for s in allowed]}"
            )

        # Appeal limit check
        if new_status == ApplicationStatus.APPEALED:
            if self._appeal_count >= MAX_APPEAL_ATTEMPTS:
                raise AppealLimitError(
                    f"Maximum appeal attempts ({MAX_APPEAL_ATTEMPTS}) exceeded"
                )
            self._appeal_count += 1

        # Compute tamper-evident hash
        timestamp = datetime.now(timezone.utc).isoformat()
        new_hash = compute_record_hash(
            app_id=app_id,
            status=new_status.value,
            timestamp=timestamp,
            previous_hash=self._hash_chain,
        )
        self._hash_chain = new_hash

        # Update state
        self.status = new_status
        self.history.append(new_status)

        logger.info(
            f"State transition: {self.history[-2].value if len(self.history) > 1 else 'init'} "
            f"→ {new_status.value} [actor={actor_user_id or 'system'}, hash={new_hash[:12]}...]"
        )

        return self.status

    def can_transition(self, new_status: ApplicationStatus) -> bool:
        """Check if a transition is allowed without performing it."""
        return new_status in ALLOWED_TRANSITIONS.get(self.status, [])

    @property
    def is_terminal(self) -> bool:
        """Check if the current state is terminal (no outgoing transitions)."""
        return len(ALLOWED_TRANSITIONS.get(self.status, [])) == 0

    @property
    def appeal_count(self) -> int:
        """Current number of appeal attempts."""
        return self._appeal_count

    @property
    def current_hash(self) -> str:
        """Current hash chain value."""
        return self._hash_chain

    def get_audit_entry(
        self,
        app_id: str,
        old_status: str,
        new_status: str,
        actor_user_id: str = "system",
    ) -> Dict[str, Any]:
        """Generate an audit log entry for a transition."""
        return {
            "event_type": "STATE_TRANSITION",
            "entity_id": app_id,
            "data": {
                "old_status": old_status,
                "new_status": new_status,
                "appeal_count": self._appeal_count,
                "hash_chain": self._hash_chain,
            },
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "actor": actor_user_id,
        }


# ---------------------------------------------------------------------------
# Duplicate Submission Tracker
# ---------------------------------------------------------------------------

class DuplicateSubmissionTracker:
    """
    Prevents duplicate application submissions.
    Tracks (user_id, scheme_id) pairs with active (non-terminal) applications.
    """

    def __init__(self):
        self._active: Dict[str, Set[str]] = {}  # user_id -> set of scheme_ids

    def check_and_register(self, user_id: str, scheme_id: str) -> None:
        """
        Check if user already has an active application for this scheme.
        Raises DuplicateSubmissionError if duplicate found.
        """
        if user_id in self._active and scheme_id in self._active[user_id]:
            raise DuplicateSubmissionError(
                f"User '{user_id}' already has an active application for scheme '{scheme_id}'"
            )
        if user_id not in self._active:
            self._active[user_id] = set()
        self._active[user_id].add(scheme_id)

    def release(self, user_id: str, scheme_id: str) -> None:
        """Release a scheme_id when application reaches terminal state."""
        if user_id in self._active:
            self._active[user_id].discard(scheme_id)
            if not self._active[user_id]:
                del self._active[user_id]


# Singleton tracker
_duplicate_tracker = DuplicateSubmissionTracker()


def get_duplicate_tracker() -> DuplicateSubmissionTracker:
    """Get the global duplicate submission tracker."""
    return _duplicate_tracker


# ---------------------------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------------------------

def is_valid_transition(from_status: str, to_status: str) -> bool:
    """
    Check if a transition from one status to another is valid.
    
    Args:
        from_status: Current status (string)
        to_status: Target status (string)
    
    Returns:
        True if transition is allowed, False otherwise
    """
    try:
        from_state = ApplicationStatus(from_status)
        to_state = ApplicationStatus(to_status)
        allowed = ALLOWED_TRANSITIONS.get(from_state, [])
        return to_state in allowed
    except (ValueError, KeyError):
        return False

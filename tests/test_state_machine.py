"""
CivicBridge AI — Application State Machine Tests
Tests valid/invalid state transitions per requirements.md.
"""
import pytest


# ---------------------------------------------------------------------------
# Embedded state machine (mirrors app/domain/state_machine.py contract)
# ---------------------------------------------------------------------------

ALLOWED_TRANSITIONS = {
    "draft": ["submitted"],
    "submitted": ["under_review"],
    "under_review": ["approved", "rejected"],
    "approved": [],
    "rejected": ["appealed"],
    "appealed": ["under_review"],
}


class InvalidTransitionError(Exception):
    pass


class ApplicationStateMachine:
    def __init__(self, initial_status: str = "draft"):
        if initial_status not in ALLOWED_TRANSITIONS:
            raise ValueError(f"Unknown status: {initial_status}")
        self.status = initial_status
        self.history = [initial_status]

    def transition(self, new_status: str) -> str:
        allowed = ALLOWED_TRANSITIONS.get(self.status, [])
        if new_status not in allowed:
            raise InvalidTransitionError(
                f"Cannot transition from '{self.status}' to '{new_status}'. "
                f"Allowed: {allowed}"
            )
        self.status = new_status
        self.history.append(new_status)
        return self.status


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestStateMachine:
    """Feature: civicbridge-ai — FR3 application state machine."""

    def test_valid_transition_draft_to_submitted(self):
        sm = ApplicationStateMachine("draft")
        result = sm.transition("submitted")
        assert result == "submitted"
        assert sm.history == ["draft", "submitted"]

    def test_invalid_transition_draft_to_approved_raises(self):
        sm = ApplicationStateMachine("draft")
        with pytest.raises(InvalidTransitionError, match="Cannot transition"):
            sm.transition("approved")

    def test_full_happy_path(self):
        """draft → submitted → under_review → approved."""
        sm = ApplicationStateMachine()
        sm.transition("submitted")
        sm.transition("under_review")
        sm.transition("approved")
        assert sm.status == "approved"
        assert sm.history == ["draft", "submitted", "under_review", "approved"]

    def test_rejection_then_appeal(self):
        """draft → submitted → under_review → rejected → appealed → under_review."""
        sm = ApplicationStateMachine()
        sm.transition("submitted")
        sm.transition("under_review")
        sm.transition("rejected")
        sm.transition("appealed")
        sm.transition("under_review")
        assert sm.status == "under_review"

    def test_approved_is_terminal(self):
        """No transitions allowed from approved state."""
        sm = ApplicationStateMachine("approved")
        with pytest.raises(InvalidTransitionError):
            sm.transition("rejected")

    def test_cannot_skip_under_review(self):
        """submitted → approved is not allowed; must go through under_review."""
        sm = ApplicationStateMachine("submitted")
        with pytest.raises(InvalidTransitionError):
            sm.transition("approved")

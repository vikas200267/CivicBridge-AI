"""
CivicBridge AI — Application Lifecycle Tests
Tests the full application lifecycle:
  draft → submitted → under_review → approved/rejected → appealed
Also tests appeal generation and status tracking.
"""
import secrets
import pytest

try:
    from app.main import app
except ImportError:
    pytest.skip("App not available", allow_module_level=True)

from fastapi.testclient import TestClient
from app.domain.models import ApplicationStatus
from app.domain.state_machine import (
    ApplicationStateMachine,
    InvalidTransitionError,
    AppealLimitError,
)
from app.services.application_service import ApplicationService
from app.infrastructure.db.sqlite_repository import SQLiteRepository

client = TestClient(app, raise_server_exceptions=False)


def _auth(role: str = "citizen") -> dict:
    resp = client.post("/auth/token", json={"user_id": f"test-lifecycle-{role}", "role": role})
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}", "X-Request-Nonce": secrets.token_urlsafe(16)}


class TestApplicationCreation:
    """Test application creation via API."""

    def test_create_application_returns_id_and_draft(self):
        """POST /apply with consent creates a draft application."""
        resp = client.post(
            "/apply",
            headers=_auth(),
            json={
                "user_id": "USR-LIFECYCLE-001",
                "scheme_id": "SCH001",
                "form_data": {"name": "Test User", "age": 20},
                "consent": True,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "application_id" in data
        assert data["status"] == "draft"

    def test_create_without_consent_rejected(self):
        """POST /apply without consent should return 400."""
        resp = client.post(
            "/apply",
            headers=_auth(),
            json={
                "user_id": "USR-LIFECYCLE-002",
                "scheme_id": "SCH001",
                "consent": False,
            },
        )
        assert resp.status_code == 400
        assert "consent" in resp.json()["detail"].lower()

    def test_application_has_timeline(self):
        """Created application should have initial timeline entry."""
        resp = client.post(
            "/apply",
            headers=_auth(),
            json={
                "user_id": "USR-LIFECYCLE-003",
                "scheme_id": "SCH001",
                "consent": True,
            },
        )
        app_id = resp.json()["application_id"]

        status_resp = client.get(f"/status/{app_id}", headers=_auth())
        assert status_resp.status_code == 200
        data = status_resp.json()
        assert data["status"] == "draft"
        assert len(data["timeline"]) >= 1
        assert data["timeline"][0]["status"] == "draft"


class TestApplicationStatusTracking:
    """Test status retrieval."""

    def test_status_404_for_nonexistent(self):
        """GET /status/{id} for unknown ID should return 404."""
        resp = client.get(f"/status/{secrets.token_urlsafe(16)}", headers=_auth())
        assert resp.status_code == 404

    def test_status_returns_full_application(self):
        """GET /status should return complete application data."""
        # Create
        create_resp = client.post(
            "/apply",
            headers=_auth(),
            json={
                "user_id": "USR-LIFECYCLE-004",
                "scheme_id": "SCH001",
                "form_data": {"test": True},
                "consent": True,
            },
        )
        app_id = create_resp.json()["application_id"]

        # Check status
        resp = client.get(f"/status/{app_id}", headers=_auth())
        assert resp.status_code == 200
        data = resp.json()
        assert data["application_id"] == app_id
        assert data["user_id"] == "USR-LIFECYCLE-004"
        assert data["scheme_id"] == "SCH001"
        assert "timeline" in data
        assert "created_at" in data


class TestStateMachineTransitions:
    """Test the application state machine (domain layer)."""

    def test_full_happy_path(self):
        """draft → submitted → under_review → approved."""
        sm = ApplicationStateMachine(ApplicationStatus.DRAFT)
        sm.transition(ApplicationStatus.SUBMITTED, app_id="TEST-HP")
        assert sm.status == ApplicationStatus.SUBMITTED
        sm.transition(ApplicationStatus.UNDER_REVIEW, app_id="TEST-HP")
        assert sm.status == ApplicationStatus.UNDER_REVIEW
        sm.transition(ApplicationStatus.APPROVED, app_id="TEST-HP")
        assert sm.status == ApplicationStatus.APPROVED
        assert sm.is_terminal

    def test_rejection_and_appeal_flow(self):
        """draft → submitted → under_review → rejected → appealed → under_review."""
        sm = ApplicationStateMachine(ApplicationStatus.DRAFT)
        sm.transition(ApplicationStatus.SUBMITTED, app_id="TEST-RA")
        sm.transition(ApplicationStatus.UNDER_REVIEW, app_id="TEST-RA")
        sm.transition(ApplicationStatus.REJECTED, app_id="TEST-RA")
        sm.transition(ApplicationStatus.APPEALED, app_id="TEST-RA")
        assert sm.status == ApplicationStatus.APPEALED
        sm.transition(ApplicationStatus.UNDER_REVIEW, app_id="TEST-RA")
        assert sm.status == ApplicationStatus.UNDER_REVIEW

    def test_cannot_skip_states(self):
        """Cannot jump from draft directly to approved."""
        sm = ApplicationStateMachine(ApplicationStatus.DRAFT)
        with pytest.raises(InvalidTransitionError):
            sm.transition(ApplicationStatus.APPROVED)

    def test_max_appeal_limit(self):
        """Cannot appeal more than 3 times."""
        sm = ApplicationStateMachine(ApplicationStatus.REJECTED)
        sm.set_appeal_count(3)
        with pytest.raises(AppealLimitError):
            sm.transition(ApplicationStatus.APPEALED)


class TestServiceLayerTransitions:
    """Test ApplicationService transitions."""

    def test_service_transition_updates_status(self):
        """ApplicationService.transition updates the status in repo."""
        repo = SQLiteRepository()
        svc = ApplicationService(repo)
        result = svc.create("USR-SVC-001", "SCH001", {"name": "Test"})
        app_id = result["application_id"]

        updated = svc.transition(app_id, "submitted", notes="Submitted by user")
        assert updated["status"] == "submitted"

        app = svc.get_status(app_id)
        assert app["status"] == "submitted"
        assert len(app["timeline"]) >= 2

    def test_service_transition_invalid_raises(self):
        """Invalid transitions via service should raise."""
        repo = SQLiteRepository()
        svc = ApplicationService(repo)
        result = svc.create("USR-SVC-002", "SCH001")
        app_id = result["application_id"]

        with pytest.raises(Exception):
            svc.transition(app_id, "approved")


class TestAppealGeneration:
    """Test appeal draft generation via API."""

    def test_appeal_endpoint_returns_draft(self):
        """POST /appeal should return an appeal draft."""
        resp = client.post(
            "/appeal",
            headers=_auth(),
            json={
                "application_id": "APP-TEST-001",
                "rejection_reason": "Income certificate expired",
                "user_context": "Certificate was issued 6 months ago",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "appeal_draft" in data
        assert len(data["appeal_draft"]) > 20

    def test_appeal_has_grounds_and_action(self):
        """Appeal result should include grounds and recommended action."""
        resp = client.post(
            "/appeal",
            headers=_auth(),
            json={
                "application_id": "APP-TEST-002",
                "rejection_reason": "Age criteria not met",
                "user_context": "",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "grounds" in data
        assert "recommended_action" in data

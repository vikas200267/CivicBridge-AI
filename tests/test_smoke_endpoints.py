"""
CivicBridge AI — Smoke Tests (Integration, Zero-Trust Compatible)
Tests API endpoints via TestClient with JWT authentication.
Self-contained — embeds a minimal FastAPI app mirroring the real API
contract so tests can run without full app wiring.
"""
import json
import secrets
import pytest
from unittest.mock import MagicMock

# We use a minimal in-test FastAPI app that mirrors the real route contracts.
# When the real app/ code is wired, replace this with:
#   from app.main import app
try:
    from app.main import app  # use real app if available
except ImportError:
    from fastapi import FastAPI, HTTPException
    from pydantic import BaseModel
    from typing import Optional, Dict, Any, List
    import uuid

    app = FastAPI(title="CivicBridge AI — Test Stub")

    # --- In-memory stores ---
    _applications: Dict[str, dict] = {}
    _crisis_active = {"active": False}

    class EligibilityRequest(BaseModel):
        user_profile: dict
        scheme_id: Optional[str] = None

    class ApplyRequest(BaseModel):
        user_id: str
        scheme_id: str
        form_data: dict = {}
        consent: bool = False

    class CrisisRequest(BaseModel):
        region: str
        crisis_type: str

    class TranslateRequest(BaseModel):
        policy_text: str
        target_language: Optional[str] = "en"

    class OpportunityRequest(BaseModel):
        user_profile: dict

    @app.post("/check-eligibility")
    def check_eligibility(req: EligibilityRequest):
        return {
            "eligible": True,
            "scheme_name": "Test Scheme",
            "matched": ["income", "age"],
            "missing": [],
            "explanation": {
                "summary": "You meet all criteria",
                "missing_criteria": [],
                "actionable_steps": [],
            },
        }

    @app.post("/suggest-opportunities")
    def suggest_opportunities(req: OpportunityRequest):
        return {
            "eligible": [{"scheme_id": "SCH001", "scheme_name": "Test", "gap_score": 1.0}],
            "near_eligible": [],
        }

    @app.post("/apply")
    def apply(req: ApplyRequest):
        if not req.consent:
            raise HTTPException(status_code=400, detail="Consent required")
        app_id = str(uuid.uuid4())
        _applications[app_id] = {
            "application_id": app_id,
            "user_id": req.user_id,
            "scheme_id": req.scheme_id,
            "status": "draft",
            "form_data": req.form_data,
            "timeline": [{"status": "draft", "timestamp": "2026-03-01T12:00:00"}],
        }
        return {"application_id": app_id, "status": "draft"}

    @app.get("/status/{application_id}")
    def status(application_id: str):
        if application_id not in _applications:
            raise HTTPException(status_code=404, detail="Application not found")
        return _applications[application_id]

    @app.post("/activate-crisis")
    def activate_crisis(req: CrisisRequest):
        _crisis_active["active"] = True
        return {
            "crisis_active": True,
            "region": req.region,
            "crisis_type": req.crisis_type,
            "priority_schemes": [{"scheme_id": "SCH003", "name": "Emergency Flood Relief"}],
        }

    @app.post("/translate")
    def translate(req: TranslateRequest):
        return {
            "simplified_text": f"Simple version: {req.policy_text[:50]}...",
            "key_points": ["Point 1", "Point 2"],
            "reading_level": "grade_3",
        }


from fastapi.testclient import TestClient

client = TestClient(app)


# ---------------------------------------------------------------------------
# Helper: get JWT auth headers
# ---------------------------------------------------------------------------
def _auth(role: str = "citizen") -> dict:
    """Get JWT auth headers for a given role."""
    resp = client.post("/auth/token", json={"user_id": f"smoke-{role}", "role": role})
    assert resp.status_code == 200, f"Token request failed ({resp.status_code}): {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}", "X-Request-Nonce": secrets.token_urlsafe(16)}


class TestSmokeEndpoints:
    """Integration smoke tests for all 6 core API endpoints."""

    def test_check_eligibility_returns_200(self):
        resp = client.post(
            "/check-eligibility",
            headers=_auth(),
            json={
                "user_profile": {"income": 180000, "age": 20, "education": "12th_pass", "category": "OBC"},
                "scheme_id": "SCH001",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        # Real app returns {eligible, matched, ...}; stub also returns {eligible, ...}
        assert "eligible" in data or "results" in data
        if "eligible" in data:
            assert "explanation" in data or "matched" in data

    def test_suggest_opportunities_returns_200(self):
        resp = client.post(
            "/suggest-opportunities",
            headers=_auth(),
            json={"user_profile": {"income": 180000, "age": 20}},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "eligible" in data
        assert "near_eligible" in data

    def test_apply_returns_application_id(self):
        resp = client.post(
            "/apply",
            headers=_auth(),
            json={
                "user_id": "USR001",
                "scheme_id": "SCH001",
                "form_data": {"name": "Test User"},
                "consent": True,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "application_id" in data
        assert data["status"] == "draft"

    def test_apply_without_consent_fails(self):
        resp = client.post(
            "/apply",
            headers=_auth(),
            json={
                "user_id": "USR001",
                "scheme_id": "SCH001",
                "consent": False,
            },
        )
        assert resp.status_code == 400

    def test_status_returns_application(self):
        # First create
        headers = _auth()
        create_resp = client.post(
            "/apply",
            headers=headers,
            json={
                "user_id": "USR002",
                "scheme_id": "SCH001",
                "consent": True,
            },
        )
        app_id = create_resp.json()["application_id"]
        # Then fetch (new nonce needed)
        fetch_headers = _auth()
        resp = client.get(f"/status/{app_id}", headers=fetch_headers)
        assert resp.status_code == 200
        assert resp.json()["status"] == "draft"

    def test_status_404_for_unknown_id(self):
        resp = client.get("/status/nonexistent-id", headers=_auth())
        assert resp.status_code == 404

    def test_activate_crisis_returns_priority_schemes(self):
        resp = client.post(
            "/activate-crisis",
            headers=_auth("admin"),
            json={"region": "Bihar", "crisis_type": "flood"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["crisis_active"] is True
        assert len(data["priority_schemes"]) > 0

    def test_translate_returns_structured_json(self):
        resp = client.post(
            "/translate",
            headers=_auth(),
            json={
                "policy_text": "The beneficiary must submit Form 16A along with attested copies of educational certificates.",
                "target_language": "hi",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert "simplified_text" in data
        assert "key_points" in data
        assert "reading_level" in data

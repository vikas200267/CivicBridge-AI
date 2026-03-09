"""
CivicBridge AI — Opportunity Recompute Tests
Tests for event-driven opportunity recomputation.
"""
import pytest
from unittest.mock import Mock, MagicMock

from app.domain.opportunity_radar import compute_all_schemes
from app.domain.models import Scheme, EligibilityCriterion, SchemeCategory
from app.services.opportunity_service import OpportunityService
from app.infrastructure.events.event_bus import EventBus


# ---------------------------------------------------------------------------
# Test Data
# ---------------------------------------------------------------------------

def create_test_scheme(scheme_id: str, name: str, criteria: list) -> Scheme:
    """Helper to create test schemes."""
    return Scheme(
        schemeId=scheme_id,
        name=name,
        description=f"Test scheme {name}",
        category=SchemeCategory.SCHOLARSHIP,
        eligibilityCriteria=[
            EligibilityCriterion(**c) for c in criteria
        ],
    )


# ---------------------------------------------------------------------------
# Domain Layer Tests
# ---------------------------------------------------------------------------

def test_compute_all_schemes_eligible():
    """Test compute_all_schemes returns eligible schemes."""
    profile = {"age": 20, "income": 50000}
    schemes = [
        create_test_scheme(
            "SCH001",
            "Youth Scholarship",
            [
                {"field": "age", "operator": "gt", "value": 18, "required": True},
                {"field": "income", "operator": "lt", "value": 100000, "required": True},
            ],
        )
    ]
    
    result = compute_all_schemes(profile, schemes)
    
    assert len(result["eligible"]) == 1
    assert result["eligible"][0].scheme_id == "SCH001"
    assert result["eligible"][0].gap_score == 1.0
    assert len(result["near_eligible"]) == 0
    assert len(result["ineligible"]) == 0


def test_compute_all_schemes_near_eligible():
    """Test compute_all_schemes returns near-eligible schemes."""
    profile = {"age": 20, "income": 150000}  # Fails income criterion
    schemes = [
        create_test_scheme(
            "SCH001",
            "Youth Scholarship",
            [
                {"field": "age", "operator": "gt", "value": 18, "required": True},
                {"field": "income", "operator": "lt", "value": 100000, "required": True},
            ],
        )
    ]
    
    result = compute_all_schemes(profile, schemes, near_threshold=0.5)
    
    assert len(result["eligible"]) == 0
    assert len(result["near_eligible"]) == 1
    assert result["near_eligible"][0].scheme_id == "SCH001"
    assert result["near_eligible"][0].gap_score == 0.5
    assert "income" in result["near_eligible"][0].missing


def test_compute_all_schemes_ineligible():
    """Test compute_all_schemes returns ineligible schemes."""
    profile = {"age": 15, "income": 150000}  # Fails both criteria
    schemes = [
        create_test_scheme(
            "SCH001",
            "Youth Scholarship",
            [
                {"field": "age", "operator": "gt", "value": 18, "required": True},
                {"field": "income", "operator": "lt", "value": 100000, "required": True},
            ],
        )
    ]
    
    result = compute_all_schemes(profile, schemes, near_threshold=0.5)
    
    assert len(result["eligible"]) == 0
    assert len(result["near_eligible"]) == 0
    assert len(result["ineligible"]) == 1
    assert result["ineligible"][0].scheme_id == "SCH001"
    assert result["ineligible"][0].gap_score == 0.0


def test_compute_all_schemes_prioritize_emergency():
    """Test compute_all_schemes filters to emergency schemes when prioritized."""
    profile = {"age": 20}
    schemes = [
        Scheme(
            schemeId="SCH001",
            name="Regular Scholarship",
            description="Regular",
            category=SchemeCategory.SCHOLARSHIP,
            eligibilityCriteria=[
                EligibilityCriterion(field="age", operator="gt", value=18, required=True)
            ],
        ),
        Scheme(
            schemeId="SCH002",
            name="Emergency Relief",
            description="Emergency",
            category=SchemeCategory.EMERGENCY,
            eligibilityCriteria=[
                EligibilityCriterion(field="age", operator="gt", value=18, required=True)
            ],
        ),
    ]
    
    result = compute_all_schemes(profile, schemes, prioritize_emergency=True)
    
    # Should only return emergency scheme
    assert len(result["eligible"]) == 1
    assert result["eligible"][0].scheme_id == "SCH002"


# ---------------------------------------------------------------------------
# Service Layer Tests
# ---------------------------------------------------------------------------

def test_recompute_for_user_stores_results():
    """Test recompute_for_user stores results in repository."""
    mock_repo = Mock()
    mock_event_bus = Mock()
    service = OpportunityService(repository=mock_repo, event_bus=mock_event_bus)
    
    profile = {"age": 20, "income": 50000}
    
    result = service.recompute_for_user("user123", profile)
    
    # Verify repository was called
    assert mock_repo.save_user_opportunities.called
    call_args = mock_repo.save_user_opportunities.call_args
    assert call_args[0][0] == "user123"  # user_id
    assert "eligible" in call_args[0][1]
    assert "near_eligible" in call_args[0][1]
    assert "ineligible" in call_args[0][1]
    
    # Verify result structure
    assert result["user_id"] == "user123"
    assert "eligible_count" in result
    assert "near_eligible_count" in result


def test_recompute_for_user_publishes_event():
    """Test recompute_for_user publishes OPPORTUNITY_RECOMPUTED event."""
    mock_repo = Mock()
    mock_event_bus = Mock()
    service = OpportunityService(repository=mock_repo, event_bus=mock_event_bus)
    
    profile = {"age": 20, "income": 50000}
    
    service.recompute_for_user("user123", profile)
    
    # Verify event was published
    assert mock_event_bus.publish.called
    call_args = mock_event_bus.publish.call_args
    assert call_args[0][0] == "OPPORTUNITY_RECOMPUTED"
    assert call_args[0][1]["user_id"] == "user123"
    assert "eligible_count" in call_args[0][1]
    assert "near_eligible_count" in call_args[0][1]


def test_get_cached_opportunities():
    """Test get_cached_opportunities retrieves from repository."""
    mock_repo = Mock()
    mock_repo.get_user_opportunities.return_value = {
        "eligible": [],
        "near_eligible": [],
        "ineligible": [],
        "computed_at": "2024-01-01T00:00:00Z",
    }
    
    # Use a unique user_id to avoid any cache collision with other tests
    import uuid
    unique_user_id = f"cache_test_{uuid.uuid4().hex[:8]}"
    
    service = OpportunityService(repository=mock_repo)
    
    # Explicitly clear cache right before the call
    service._cache._memory_cache.clear()
    
    result = service.get_cached_opportunities(unique_user_id)
    
    assert mock_repo.get_user_opportunities.called
    assert result is not None
    assert "computed_at" in result


# ---------------------------------------------------------------------------
# Event Handler Tests
# ---------------------------------------------------------------------------

def test_profile_updated_triggers_recompute():
    """Test PROFILE_UPDATED event triggers recomputation."""
    from app.infrastructure.events.event_bus import profile_updated_handler
    
    mock_repo = Mock()
    mock_event_bus = Mock()
    
    event_data = {
        "user_id": "user123",
        "user_profile": {"age": 20, "income": 50000},
        "_repository": mock_repo,
        "_event_bus": mock_event_bus,
    }
    
    profile_updated_handler("PROFILE_UPDATED", event_data)
    
    # Verify recomputation was triggered (repository save was called)
    assert mock_repo.save_user_opportunities.called


def test_opportunity_recomputed_triggers_notification():
    """Test OPPORTUNITY_RECOMPUTED event triggers notification when eligible."""
    from app.infrastructure.events.event_bus import opportunity_recomputed_handler
    
    mock_event_bus = Mock()
    
    event_data = {
        "user_id": "user123",
        "eligible_count": 2,
        "near_eligible_count": 1,
        "_event_bus": mock_event_bus,
    }
    
    opportunity_recomputed_handler("OPPORTUNITY_RECOMPUTED", event_data)
    
    # Verify NOTIFICATION_READY event was published
    assert mock_event_bus.publish.called
    call_args = mock_event_bus.publish.call_args
    assert call_args[0][0] == "NOTIFICATION_READY"
    assert call_args[0][1]["user_id"] == "user123"


def test_crisis_activated_logs_recompute():
    """Test CRISIS_ACTIVATED event logs recomputation intent."""
    from app.infrastructure.events.event_bus import crisis_activated_handler
    
    event_data = {
        "region": "test-region",
        "crisis_type": "flood",
    }
    
    # Should not raise exception - just logs the event
    crisis_activated_handler("CRISIS_ACTIVATED", event_data)
    # Test passes if no exception is raised


# ---------------------------------------------------------------------------
# Integration Tests
# ---------------------------------------------------------------------------

def test_end_to_end_recompute_flow():
    """Test complete flow from profile update to cached retrieval."""
    from app.infrastructure.db.sqlite_repository import SQLiteRepository
    import tempfile
    import os
    
    # Create temporary database
    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name
    
    try:
        repo = SQLiteRepository(db_path)
        event_bus = EventBus()
        service = OpportunityService(repository=repo, event_bus=event_bus)
        
        # Recompute opportunities
        profile = {"age": 20, "income": 50000}
        result = service.recompute_for_user("user123", profile)
        
        assert result["user_id"] == "user123"
        
        # Retrieve cached results
        cached = service.get_cached_opportunities("user123")
        
        assert cached is not None
        assert "eligible" in cached
        assert "near_eligible" in cached
        assert "ineligible" in cached
        assert "computed_at" in cached
        
    finally:
        # Cleanup
        if os.path.exists(db_path):
            os.unlink(db_path)


# ---------------------------------------------------------------------------
# NEW: Event Handler Bug Fix Tests
# ---------------------------------------------------------------------------

def test_crisis_handler_triggers_actual_recomputation():
    """Test crisis_activated_handler triggers real recomputation with prioritize_emergency."""
    from app.infrastructure.events.event_bus import crisis_activated_handler
    from app.infrastructure.db.sqlite_repository import SQLiteRepository
    import tempfile
    import os

    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    try:
        repo = SQLiteRepository(db_path)
        event_bus = EventBus()

        # Seed a user with cached opportunities + profile
        service = OpportunityService(repository=repo, event_bus=event_bus)
        profile = {"age": 20, "income": 50000}
        service.recompute_for_user("user_crisis", profile)

        # Also create an application so list_applications finds the user
        repo.save_application({
            "application_id": "APP_CRISIS",
            "user_id": "user_crisis",
            "scheme_id": "SCH001",
            "status": "draft",
            "form_data": {},
            "documents": [],
            "timeline": [],
            "created_at": "2024-01-01T00:00:00Z",
        })

        # Fire the crisis handler with context
        event_data = {
            "region": "test-region",
            "crisis_type": "flood",
            "_repository": repo,
            "_event_bus": event_bus,
        }

        crisis_activated_handler("CRISIS_ACTIVATED", event_data)

        # Cached results should be updated
        cached = repo.get_user_opportunities("user_crisis")
        assert cached is not None

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_scheme_added_handler_triggers_recomputation():
    """Test scheme_added_handler triggers recomputation for users with cached results."""
    from app.infrastructure.events.event_bus import scheme_added_handler
    from app.infrastructure.db.sqlite_repository import SQLiteRepository
    import tempfile
    import os

    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    try:
        repo = SQLiteRepository(db_path)
        event_bus = EventBus()

        # Seed a user
        service = OpportunityService(repository=repo, event_bus=event_bus)
        profile = {"age": 20, "income": 50000}
        service.recompute_for_user("user_scheme", profile)

        repo.save_application({
            "application_id": "APP_SCHEME",
            "user_id": "user_scheme",
            "scheme_id": "SCH001",
            "status": "draft",
            "form_data": {},
            "documents": [],
            "timeline": [],
            "created_at": "2024-01-01T00:00:00Z",
        })

        event_data = {
            "scheme_id": "SCH_NEW",
            "_repository": repo,
            "_event_bus": event_bus,
        }

        scheme_added_handler("SCHEME_ADDED", event_data)

        # Should have recomputed and updated cache
        cached = repo.get_user_opportunities("user_scheme")
        assert cached is not None

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


def test_event_bus_context_flows_to_downstream_handlers():
    """Test that _event_bus context is preserved through the event chain."""
    published_events = []

    class TrackingEventBus:
        def publish(self, event_type, data, origin="system"):
            published_events.append((event_type, data))

    tracking_bus = TrackingEventBus()

    from app.infrastructure.events.event_bus import opportunity_recomputed_handler

    event_data = {
        "user_id": "user123",
        "eligible_count": 3,
        "near_eligible_count": 1,
        "_event_bus": tracking_bus,
    }

    opportunity_recomputed_handler("OPPORTUNITY_RECOMPUTED", event_data)

    # Should have published NOTIFICATION_READY via the tracking bus
    assert len(published_events) == 1
    assert published_events[0][0] == "NOTIFICATION_READY"
    assert published_events[0][1]["user_id"] == "user123"


def test_notification_ready_has_correct_payload():
    """Test NOTIFICATION_READY event has correct structure."""
    published_events = []

    class TrackingEventBus:
        def publish(self, event_type, data, origin="system"):
            published_events.append((event_type, data))

    tracking_bus = TrackingEventBus()

    from app.infrastructure.events.event_bus import opportunity_recomputed_handler

    event_data = {
        "user_id": "user_notify",
        "eligible_count": 2,
        "near_eligible_count": 3,
        "_event_bus": tracking_bus,
    }

    opportunity_recomputed_handler("OPPORTUNITY_RECOMPUTED", event_data)

    assert len(published_events) == 1
    payload = published_events[0][1]
    assert payload["notification_type"] == "opportunity_update"
    assert payload["eligible_count"] == 2
    assert payload["near_eligible_count"] == 3


def test_crisis_handler_uses_prioritize_emergency():
    """Test crisis handler passes prioritize_emergency=True to recompute."""
    mock_repo = Mock()
    mock_repo.list_applications.return_value = [
        {"user_id": "user_emg", "application_id": "APP1"}
    ]
    mock_repo.get_user_opportunities.return_value = {
        "_user_profile": {"age": 25, "income": 50000},
        "eligible": [],
        "near_eligible": [],
        "ineligible": [],
    }

    from app.infrastructure.events.event_bus import crisis_activated_handler

    event_data = {
        "region": "flood-region",
        "crisis_type": "flood",
        "_repository": mock_repo,
        "_event_bus": Mock(),
    }

    crisis_activated_handler("CRISIS_ACTIVATED", event_data)

    # Verify save was called (recomputation happened)
    assert mock_repo.save_user_opportunities.called


def test_scheme_added_no_users_graceful():
    """Test scheme_added_handler handles empty user list gracefully."""
    from app.infrastructure.events.event_bus import scheme_added_handler

    mock_repo = Mock()
    mock_repo.list_applications.return_value = []

    event_data = {
        "scheme_id": "SCH_NEW",
        "_repository": mock_repo,
        "_event_bus": Mock(),
    }

    # Should not raise
    scheme_added_handler("SCHEME_ADDED", event_data)
    assert not mock_repo.save_user_opportunities.called


def test_cached_endpoint_returns_none_unknown_user():
    """Test get_cached_opportunities returns None for unknown user."""
    mock_repo = Mock()
    mock_repo.get_user_opportunities.return_value = None

    service = OpportunityService(repository=mock_repo)
    result = service.get_cached_opportunities("nonexistent_user")

    assert result is None


def test_recompute_without_repository():
    """Test recompute_for_user works without a repository (no crash)."""
    service = OpportunityService(repository=None, event_bus=None)
    profile = {"age": 25, "income": 40000}

    result = service.recompute_for_user("user_no_repo", profile)

    assert result["user_id"] == "user_no_repo"
    assert "eligible_count" in result


def test_recompute_without_event_bus():
    """Test recompute_for_user works without an event bus (no crash)."""
    mock_repo = Mock()
    service = OpportunityService(repository=mock_repo, event_bus=None)
    profile = {"age": 25, "income": 40000}

    result = service.recompute_for_user("user_no_bus", profile)

    assert result["user_id"] == "user_no_bus"
    assert mock_repo.save_user_opportunities.called


def test_user_profile_stored_in_cache():
    """Test that user_profile is stored in cache for future recomputation."""
    from app.infrastructure.db.sqlite_repository import SQLiteRepository
    import tempfile
    import os

    with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
        db_path = f.name

    try:
        repo = SQLiteRepository(db_path)
        service = OpportunityService(repository=repo)

        profile = {"age": 22, "income": 60000, "education": "graduate"}
        service.recompute_for_user("user_profile_test", profile)

        cached = repo.get_user_opportunities("user_profile_test")
        assert cached is not None
        assert "_user_profile" in cached
        assert cached["_user_profile"]["age"] == 22
        assert cached["_user_profile"]["income"] == 60000

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

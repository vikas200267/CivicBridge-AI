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
    service = OpportunityService(repository=mock_repo)
    
    result = service.get_cached_opportunities("user123")
    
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


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

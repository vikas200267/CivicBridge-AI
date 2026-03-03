"""
CivicBridge AI — Offline Sync Tests
Test offline operation queueing, sync replay, and conflict resolution.
"""
import pytest
from datetime import datetime, timezone

from app.domain.sync import (
    ConflictResolution,
    EntityType,
    OperationType,
    SyncOperation,
    SyncStatus,
)
from app.infrastructure.db.sqlite_repository import SQLiteRepository
from app.infrastructure.sync.sync_manager import SyncManager


@pytest.fixture
def repo():
    """Create a test repository with in-memory database."""
    return SQLiteRepository(":memory:")


@pytest.fixture
def sync_manager(repo):
    """Create a sync manager with test repository."""
    return SyncManager(repo)


# ---------------------------------------------------------------------------
# Test: Queue Operations
# ---------------------------------------------------------------------------

def test_queue_operation(sync_manager, repo):
    """Test queueing an offline operation."""
    operation_id = sync_manager.queue_operation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.CREATE,
        entity_id="APP001",
        payload={"user_id": "U001", "scheme_id": "SCH001", "status": "draft"},
        user_id="U001",
    )
    
    assert operation_id is not None
    
    # Verify operation was saved
    pending = repo.get_pending_operations()
    assert len(pending) == 1
    assert pending[0]["entity_id"] == "APP001"
    assert pending[0]["status"] == "pending"


def test_queue_multiple_operations(sync_manager, repo):
    """Test queueing multiple operations."""
    op1 = sync_manager.queue_operation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.CREATE,
        entity_id="APP001",
        payload={"status": "draft"},
    )
    
    op2 = sync_manager.queue_operation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.UPDATE,
        entity_id="APP001",
        payload={"status": "submitted"},
    )
    
    pending = repo.get_pending_operations()
    assert len(pending) == 2
    assert pending[0]["operation_id"] == op1
    assert pending[1]["operation_id"] == op2


# ---------------------------------------------------------------------------
# Test: Sync Queue Processing
# ---------------------------------------------------------------------------

def test_process_empty_queue(sync_manager):
    """Test processing an empty sync queue."""
    result = sync_manager.process_sync_queue()
    
    assert result["processed"] == 0
    assert result["succeeded"] == 0
    assert result["failed"] == 0


def test_sync_application_create(sync_manager, repo):
    """Test syncing a new application creation."""
    # Queue operation
    sync_manager.queue_operation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.CREATE,
        entity_id="APP001",
        payload={
            "application_id": "APP001",
            "user_id": "U001",
            "scheme_id": "SCH001",
            "status": "draft",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    
    # Process queue
    result = sync_manager.process_sync_queue()
    
    assert result["processed"] == 1
    assert result["succeeded"] == 1
    assert result["failed"] == 0
    
    # Verify application was created
    app = repo.get_application("APP001")
    assert app is not None
    assert app["status"] == "draft"


def test_sync_application_update(sync_manager, repo):
    """Test syncing an application update."""
    # Create initial application
    repo.save_application({
        "application_id": "APP001",
        "user_id": "U001",
        "scheme_id": "SCH001",
        "status": "draft",
        "created_at": datetime.now(timezone.utc).isoformat(),
    })
    
    # Queue update operation
    sync_manager.queue_operation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.UPDATE,
        entity_id="APP001",
        payload={
            "application_id": "APP001",
            "user_id": "U001",
            "scheme_id": "SCH001",
            "status": "submitted",
            "created_at": datetime.now(timezone.utc).isoformat(),
        },
    )
    
    # Process queue
    result = sync_manager.process_sync_queue()
    
    assert result["succeeded"] == 1
    
    # Verify application was updated
    app = repo.get_application("APP001")
    assert app["status"] == "submitted"


def test_sync_consent_append_only(sync_manager, repo):
    """Test syncing consent records (append-only)."""
    # Queue consent operation
    sync_manager.queue_operation(
        entity_type=EntityType.CONSENT,
        operation_type=OperationType.CREATE,
        entity_id="U001",
        payload={
            "user_id": "U001",
            "purpose": "application_create",
            "granted": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )
    
    # Process queue
    result = sync_manager.process_sync_queue()
    
    assert result["succeeded"] == 1
    assert result["conflicts"] == 0  # Consents never conflict
    
    # Verify consent was saved
    consents = repo.get_consents("U001")
    assert len(consents) == 1
    assert consents[0]["purpose"] == "application_create"


# ---------------------------------------------------------------------------
# Test: Conflict Resolution
# ---------------------------------------------------------------------------

def test_conflict_profile_merge(repo):
    """Test profile conflict resolution with merge strategy."""
    local_data = {
        "user_id": "U001",
        "name": "John Doe",
        "income": 50000,
        "updated_at": "2026-03-03T12:00:00Z",
    }
    
    remote_data = {
        "user_id": "U001",
        "name": "John Smith",  # Different
        "education": "bachelor",  # New field
        "updated_at": "2026-03-03T11:00:00Z",  # Older
    }
    
    merged = ConflictResolution.resolve_profile_conflict(local_data, remote_data)
    
    # Local is newer, so local name wins
    assert merged["name"] == "John Doe"
    # Remote field is preserved
    assert merged["education"] == "bachelor"
    # Local field is added
    assert merged["income"] == 50000
    # Timestamp is latest
    assert merged["updated_at"] == "2026-03-03T12:00:00Z"


def test_conflict_application_state_machine(repo):
    """Test application conflict resolution with state machine validation."""
    local_data = {
        "application_id": "APP001",
        "status": "submitted",
        "timeline": [{"status": "submitted", "timestamp": "2026-03-03T12:00:00Z"}],
    }
    
    remote_data = {
        "application_id": "APP001",
        "status": "draft",
        "timeline": [{"status": "draft", "timestamp": "2026-03-03T11:00:00Z"}],
    }
    
    merged, conflict = ConflictResolution.resolve_application_conflict(
        local_data, remote_data
    )
    
    # Local has valid forward transition - should be applied
    assert merged["status"] == "submitted"
    assert not conflict


def test_conflict_application_invalid_transition(repo):
    """Test application conflict with invalid state transition."""
    local_data = {
        "application_id": "APP001",
        "status": "draft",  # Trying to go backward
        "timeline": [{"status": "draft", "timestamp": "2026-03-03T12:00:00Z"}],
    }
    
    remote_data = {
        "application_id": "APP001",
        "status": "approved",  # Already approved
        "timeline": [{"status": "approved", "timestamp": "2026-03-03T11:00:00Z"}],
    }
    
    merged, conflict = ConflictResolution.resolve_application_conflict(
        local_data, remote_data
    )
    
    # Invalid transition - remote wins
    assert merged["status"] == "approved"
    assert conflict


# ---------------------------------------------------------------------------
# Test: Retry Logic
# ---------------------------------------------------------------------------

def test_retry_increment(sync_manager, repo):
    """Test retry count increments on failure."""
    # Queue operation
    operation_id = sync_manager.queue_operation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.CREATE,
        entity_id="APP001",
        payload={},  # Invalid payload - will fail
    )
    
    # Process queue (will fail due to missing fields)
    result = sync_manager.process_sync_queue()
    
    # Operation should have failed
    assert result["failed"] == 1
    
    # Check retry count was incremented
    pending = repo.get_pending_operations()
    assert len(pending) == 1
    assert pending[0]["retry_count"] == 1


def test_max_retries_exceeded(sync_manager, repo):
    """Test operation marked as failed after max retries."""
    # Create operation with max retries already reached
    operation = SyncOperation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.CREATE,
        entity_id="APP001",
        payload={},
        retry_count=5,  # Already at max
    )
    
    repo.save_offline_operation(operation.model_dump())
    
    # Process queue
    result = sync_manager.process_sync_queue()
    
    # Should be marked as failed
    assert result["failed"] == 1
    
    # Check operation is in failed state
    failed = repo.get_failed_operations()
    assert len(failed) == 1
    assert "Max retries" in failed[0]["error_message"]


# ---------------------------------------------------------------------------
# Test: Sync Status
# ---------------------------------------------------------------------------

def test_sync_status_empty(sync_manager):
    """Test sync status with empty queue."""
    status = sync_manager.get_sync_status()
    
    assert status["pending_count"] == 0
    assert status["failed_count"] == 0
    assert status["oldest_pending"] is None


def test_sync_status_with_operations(sync_manager, repo):
    """Test sync status with pending and failed operations."""
    # Queue some operations
    sync_manager.queue_operation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.CREATE,
        entity_id="APP001",
        payload={"status": "draft"},
    )
    
    sync_manager.queue_operation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.CREATE,
        entity_id="APP002",
        payload={"status": "draft"},
    )
    
    # Mark one as failed
    pending = repo.get_pending_operations()
    repo.mark_operation_failed(pending[0]["operation_id"], "Test failure")
    
    # Get status
    status = sync_manager.get_sync_status()
    
    assert status["pending_count"] == 1
    assert status["failed_count"] == 1
    assert status["oldest_pending"] is not None


# ---------------------------------------------------------------------------
# Test: Idempotent Replay
# ---------------------------------------------------------------------------

def test_idempotent_application_create(sync_manager, repo):
    """Test that replaying a create operation is idempotent."""
    payload = {
        "application_id": "APP001",
        "user_id": "U001",
        "scheme_id": "SCH001",
        "status": "draft",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    
    # Queue and process first time
    sync_manager.queue_operation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.CREATE,
        entity_id="APP001",
        payload=payload,
    )
    sync_manager.process_sync_queue()
    
    # Queue and process again (simulating duplicate)
    sync_manager.queue_operation(
        entity_type=EntityType.APPLICATION,
        operation_type=OperationType.CREATE,
        entity_id="APP001",
        payload=payload,
    )
    result = sync_manager.process_sync_queue()
    
    # Should detect conflict but not fail
    assert result["succeeded"] == 1
    assert result["conflicts"] == 1
    
    # Application should still exist
    app = repo.get_application("APP001")
    assert app is not None


# ---------------------------------------------------------------------------
# Test: Connectivity Detection
# ---------------------------------------------------------------------------

def test_is_online():
    """Test connectivity detection."""
    # For MVP, always returns True
    assert SyncManager.is_online() is True

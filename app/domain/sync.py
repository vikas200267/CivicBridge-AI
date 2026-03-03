"""
CivicBridge AI — Sync Domain Models
Pure domain logic for offline-first synchronization.
Defines sync operations and conflict resolution rules.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional
from pydantic import BaseModel, Field
import secrets


class EntityType(str, Enum):
    """Types of entities that can be synced."""
    APPLICATION = "application"
    PROFILE = "profile"
    CONSENT = "consent"
    OPPORTUNITY = "opportunity"


class OperationType(str, Enum):
    """Types of operations that can be synced."""
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"


class SyncStatus(str, Enum):
    """Status of a sync operation."""
    PENDING = "pending"
    SYNCED = "synced"
    FAILED = "failed"
    CONFLICT = "conflict"


class SyncOperation(BaseModel):
    """
    Represents a single sync operation to be replayed.
    
    Pure domain model - no I/O, no database calls.
    """
    operation_id: str = Field(default_factory=lambda: secrets.token_urlsafe(16))
    entity_type: EntityType
    operation_type: OperationType
    entity_id: str  # ID of the entity being synced
    payload: Dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    retry_count: int = 0
    status: SyncStatus = SyncStatus.PENDING
    error_message: Optional[str] = None
    user_id: Optional[str] = None  # For audit trail


class ConflictResolutionStrategy(str, Enum):
    """Strategies for resolving sync conflicts."""
    LAST_WRITE_WINS = "last_write_wins"
    MERGE_NON_CONFLICTING = "merge_non_conflicting"
    REMOTE_WINS = "remote_wins"
    LOCAL_WINS = "local_wins"
    APPEND_ONLY = "append_only"


class ConflictResolution:
    """
    Pure logic for conflict resolution.
    
    No I/O - only deterministic decision making.
    """
    
    @staticmethod
    def resolve_profile_conflict(
        local_data: Dict[str, Any],
        remote_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Resolve profile update conflicts.
        
        Strategy: Merge non-conflicting fields, last-write-wins for conflicts.
        
        Args:
            local_data: Local (offline) profile data
            remote_data: Remote (server) profile data
        
        Returns:
            Merged profile data
        """
        # Start with remote as base
        merged = dict(remote_data)
        
        # Get timestamps
        local_ts = local_data.get("updated_at", "")
        remote_ts = remote_data.get("updated_at", "")
        
        # Merge field by field
        for key, local_value in local_data.items():
            if key in ("updated_at", "created_at"):
                continue  # Skip metadata
            
            remote_value = remote_data.get(key)
            
            # If field doesn't exist remotely, add it
            if remote_value is None:
                merged[key] = local_value
            # If values differ, use last-write-wins
            elif local_value != remote_value:
                if local_ts > remote_ts:
                    merged[key] = local_value
                # else: keep remote value
        
        # Update timestamp to latest
        merged["updated_at"] = max(local_ts, remote_ts) if local_ts and remote_ts else (local_ts or remote_ts)
        
        return merged
    
    @staticmethod
    def resolve_application_conflict(
        local_data: Dict[str, Any],
        remote_data: Dict[str, Any],
    ) -> tuple[Dict[str, Any], bool]:
        """
        Resolve application state conflicts.
        
        Strategy: State machine validation - cannot move backward.
        
        Args:
            local_data: Local application data
            remote_data: Remote application data
        
        Returns:
            (merged_data, conflict_detected)
        """
        from app.domain.state_machine import is_valid_transition
        
        local_status = local_data.get("status", "draft")
        remote_status = remote_data.get("status", "draft")
        
        # If statuses match, merge other fields
        if local_status == remote_status:
            merged = dict(remote_data)
            # Merge timeline
            local_timeline = local_data.get("timeline", [])
            remote_timeline = remote_data.get("timeline", [])
            # Combine and deduplicate by timestamp
            all_events = {e.get("timestamp"): e for e in remote_timeline + local_timeline}
            merged["timeline"] = sorted(all_events.values(), key=lambda e: e.get("timestamp", ""))
            return merged, False
        
        # Check if local transition is valid from remote state
        if is_valid_transition(remote_status, local_status):
            # Local has valid forward transition - apply it
            merged = dict(local_data)
            # Preserve remote timeline and append local changes
            merged["timeline"] = remote_data.get("timeline", []) + local_data.get("timeline", [])
            return merged, False
        
        # Check if remote is ahead
        if is_valid_transition(local_status, remote_status):
            # Remote is ahead - accept remote state
            return remote_data, True
        
        # Invalid transition - conflict
        # Keep remote state, mark conflict
        return remote_data, True
    
    @staticmethod
    def resolve_consent_conflict(
        local_data: Dict[str, Any],
        remote_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Resolve consent conflicts.
        
        Strategy: Append-only. Never overwrite consent records.
        
        Args:
            local_data: Local consent data
            remote_data: Remote consent data
        
        Returns:
            Merged consent data (append-only)
        """
        # Consents are append-only
        # Both local and remote should be preserved
        # This is handled at the repository level by creating separate records
        # Here we just return local data to be appended
        return local_data


class SyncResult(BaseModel):
    """Result of a sync operation."""
    operation_id: str
    success: bool
    conflict_detected: bool = False
    resolution_strategy: Optional[str] = None
    error_message: Optional[str] = None
    synced_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

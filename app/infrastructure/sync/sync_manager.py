"""
CivicBridge AI — Sync Manager
Manages offline operation queue and synchronization with remote server.
Handles connectivity detection, retry logic, and conflict resolution.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.domain.sync import (
    ConflictResolution,
    EntityType,
    OperationType,
    SyncOperation,
    SyncResult,
    SyncStatus,
)
from app.infrastructure.db.repository import Repository

logger = logging.getLogger(__name__)

# Try to import EventBus (may be None if not available)
try:
    from app.infrastructure.events.event_bus import EventBus
except ImportError:
    EventBus = None

# Maximum retry attempts before marking operation as failed
MAX_RETRY_ATTEMPTS = 5


class SyncManager:
    """
    Manages offline-first synchronization.
    
    Responsibilities:
    - Queue operations when offline
    - Replay operations when online
    - Handle conflicts using domain resolution rules
    - Implement exponential backoff retry
    """
    
    def __init__(self, repository: Repository, event_bus=None):
        self._repo = repository
        self._event_bus = event_bus
        self._last_sync_time: Optional[str] = None
    
    def queue_operation(
        self,
        entity_type: EntityType,
        operation_type: OperationType,
        entity_id: str,
        payload: Dict[str, Any],
        user_id: Optional[str] = None,
    ) -> str:
        """
        Queue an operation for later synchronization.
        
        Args:
            entity_type: Type of entity (application, profile, etc.)
            operation_type: Type of operation (create, update, delete)
            entity_id: ID of the entity
            payload: Operation data
            user_id: User performing the operation
        
        Returns:
            operation_id: Unique identifier for the queued operation
        """
        operation = SyncOperation(
            entity_type=entity_type,
            operation_type=operation_type,
            entity_id=entity_id,
            payload=payload,
            user_id=user_id,
        )
        
        self._repo.save_offline_operation(operation.model_dump())
        logger.info(
            f"Queued {operation_type.value} operation for {entity_type.value} "
            f"{entity_id} [operation_id={operation.operation_id}]"
        )
        
        return operation.operation_id

    
    def process_sync_queue(self) -> Dict[str, Any]:
        """
        Process all pending operations in the sync queue.
        
        Returns:
            Summary of sync results: {
                "processed": int,
                "succeeded": int,
                "failed": int,
                "conflicts": int,
                "results": List[SyncResult]
            }
        """
        pending_ops = self._repo.get_pending_operations()
        
        if not pending_ops:
            logger.info("No pending operations to sync")
            return {
                "processed": 0,
                "succeeded": 0,
                "failed": 0,
                "conflicts": 0,
                "results": [],
            }
        
        logger.info(f"Processing {len(pending_ops)} pending operations")
        
        results = []
        succeeded = 0
        failed = 0
        conflicts = 0
        
        for op_data in pending_ops:
            operation = SyncOperation(**op_data)
            result = self._sync_operation(operation)
            results.append(result)
            
            if result.success:
                succeeded += 1
            else:
                failed += 1
            
            if result.conflict_detected:
                conflicts += 1
        
        summary = {
            "processed": len(pending_ops),
            "succeeded": succeeded,
            "failed": failed,
            "conflicts": conflicts,
            "results": [r.model_dump() for r in results],
        }
        
        # Track last sync time
        self._last_sync_time = datetime.now(timezone.utc).isoformat()
        
        # Publish SYNC_COMPLETED event for audit trail
        if self._event_bus:
            try:
                self._event_bus.publish(
                    "SYNC_COMPLETED",
                    {
                        "processed": succeeded + failed,
                        "succeeded": succeeded,
                        "failed": failed,
                        "conflicts": conflicts,
                    },
                    origin="system",
                )
            except Exception as e:
                logger.warning(f"Failed to publish SYNC_COMPLETED event: {e}")
        
        logger.info(
            f"Sync complete: {succeeded} succeeded, {failed} failed, "
            f"{conflicts} conflicts"
        )
        
        return summary
    
    def _sync_operation(self, operation: SyncOperation) -> SyncResult:
        """
        Sync a single operation with conflict resolution.
        
        Args:
            operation: The operation to sync
        
        Returns:
            SyncResult with outcome
        """
        try:
            # Check if we've exceeded max retries
            if operation.retry_count >= MAX_RETRY_ATTEMPTS:
                self._repo.mark_operation_failed(
                    operation.operation_id,
                    f"Max retries ({MAX_RETRY_ATTEMPTS}) exceeded"
                )
                return SyncResult(
                    operation_id=operation.operation_id,
                    success=False,
                    error_message=f"Max retries exceeded",
                )
            
            # Attempt to apply the operation
            conflict_detected = False
            resolution_strategy = None
            
            if operation.entity_type == EntityType.APPLICATION:
                conflict_detected = self._sync_application(operation)
                resolution_strategy = "state_machine_validation"
            
            elif operation.entity_type == EntityType.PROFILE:
                conflict_detected = self._sync_profile(operation)
                resolution_strategy = "merge_non_conflicting"
            
            elif operation.entity_type == EntityType.CONSENT:
                self._sync_consent(operation)
                resolution_strategy = "append_only"
            
            elif operation.entity_type == EntityType.OPPORTUNITY:
                self._sync_opportunity(operation)
                resolution_strategy = "last_write_wins"
            
            # Mark as synced
            self._repo.mark_operation_synced(operation.operation_id)
            
            return SyncResult(
                operation_id=operation.operation_id,
                success=True,
                conflict_detected=conflict_detected,
                resolution_strategy=resolution_strategy,
            )
        
        except Exception as e:
            logger.error(
                f"Failed to sync operation {operation.operation_id}: {e}"
            )
            
            # Increment retry count
            self._repo.increment_operation_retry(operation.operation_id)
            
            return SyncResult(
                operation_id=operation.operation_id,
                success=False,
                error_message=str(e),
            )
    
    def _sync_application(self, operation: SyncOperation) -> bool:
        """
        Sync an application operation with state machine validation.
        
        Returns:
            True if conflict was detected and resolved
        """
        entity_id = operation.entity_id
        local_data = operation.payload
        
        # Get remote data
        remote_data = self._repo.get_application(entity_id)
        
        if operation.operation_type == OperationType.CREATE:
            if remote_data is None:
                # No conflict - create
                self._repo.save_application(local_data)
                return False
            else:
                # Already exists - conflict
                logger.warning(
                    f"Application {entity_id} already exists remotely - "
                    f"skipping create"
                )
                return True
        
        elif operation.operation_type == OperationType.UPDATE:
            if remote_data is None:
                # Remote doesn't exist - treat as create
                self._repo.save_application(local_data)
                return False
            
            # Resolve conflict using state machine rules
            merged_data, conflict = ConflictResolution.resolve_application_conflict(
                local_data, remote_data
            )
            self._repo.save_application(merged_data)
            return conflict
        
        elif operation.operation_type == OperationType.DELETE:
            # Delete is idempotent
            # Note: We don't have delete_application in repository yet
            # For now, mark as inactive
            if remote_data:
                remote_data["status"] = "deleted"
                self._repo.save_application(remote_data)
            return False
        
        return False
    
    def _sync_profile(self, operation: SyncOperation) -> bool:
        """
        Sync a profile operation with merge strategy.
        
        Returns:
            True if conflict was detected and resolved
        """
        # For MVP, we don't have a separate profile table
        # Profiles are embedded in applications or user records
        # This is a placeholder for future implementation
        logger.info(f"Profile sync not yet implemented for {operation.entity_id}")
        return False
    
    def _sync_consent(self, operation: SyncOperation) -> bool:
        """
        Sync a consent operation (append-only).
        
        Returns:
            False (consents never conflict - append-only)
        """
        consent_data = operation.payload
        
        # Consents are append-only - always create new record
        self._repo.save_consent(consent_data)
        
        return False
    
    def _sync_opportunity(self, operation: SyncOperation) -> bool:
        """
        Sync an opportunity cache operation (last-write-wins).
        
        Returns:
            False (opportunity cache uses last-write-wins)
        """
        user_id = operation.entity_id
        opportunities = operation.payload
        
        # Last-write-wins for opportunity cache
        self._repo.save_user_opportunities(user_id, opportunities)
        
        return False
    
    def get_sync_status(self) -> Dict[str, Any]:
        """
        Get current sync queue status.
        
        Returns:
            {
                "pending_count": int,
                "failed_count": int,
                "oldest_pending": Optional[str],  # ISO timestamp
            }
        """
        pending_ops = self._repo.get_pending_operations()
        failed_ops = self._repo.get_failed_operations()
        
        oldest_pending = None
        if pending_ops:
            # Find oldest timestamp
            timestamps = [op.get("timestamp") for op in pending_ops if op.get("timestamp")]
            if timestamps:
                oldest_pending = min(timestamps)
        
        return {
            "pending_count": len(pending_ops),
            "failed_count": len(failed_ops),
            "oldest_pending": oldest_pending,
            "last_sync_time": self._last_sync_time,
        }
    
    @staticmethod
    def is_online() -> bool:
        """
        Check if we have connectivity to remote server.
        
        For MVP: Always return True (assume online).
        Production: Implement actual connectivity check.
        """
        # TODO: Implement real connectivity check
        # - Try to reach health endpoint
        # - Check network interface status
        # - Use exponential backoff for checks
        return True

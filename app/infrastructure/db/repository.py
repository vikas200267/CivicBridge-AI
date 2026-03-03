"""
CivicBridge AI — Repository Interface
Abstract base class for data storage operations.
Implementations: SQLite (local dev), DynamoDB (AWS).
"""
from __future__ import annotations

import abc
from typing import Any, Dict, List, Optional


class Repository(abc.ABC):
    """Abstract repository interface for CivicBridge data operations."""

    # --- Applications ---

    @abc.abstractmethod
    def save_application(self, application: Dict[str, Any]) -> None:
        """Persist an application record."""
        ...

    @abc.abstractmethod
    def get_application(self, application_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve an application by ID."""
        ...

    @abc.abstractmethod
    def update_application(self, application_id: str, updates: Dict[str, Any]) -> None:
        """Update fields on an existing application."""
        ...

    @abc.abstractmethod
    def list_applications(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """List applications, optionally filtered by user_id."""
        ...

    # --- Consent ---

    @abc.abstractmethod
    def save_consent(self, consent: Dict[str, Any]) -> None:
        """Persist a consent record."""
        ...

    @abc.abstractmethod
    def get_consents(self, user_id: str) -> List[Dict[str, Any]]:
        """Retrieve consent records for a user."""
        ...

    # --- Audit ---

    @abc.abstractmethod
    def save_audit(self, audit: Dict[str, Any]) -> None:
        """Persist an audit event."""
        ...

    # --- Opportunity Cache ---

    @abc.abstractmethod
    def save_user_opportunities(
        self, user_id: str, opportunities: Dict[str, Any]
    ) -> None:
        """
        Persist computed opportunity results for a user.
        
        Args:
            user_id: User identifier
            opportunities: Dict with keys: eligible, near_eligible, ineligible
        """
        ...

    @abc.abstractmethod
    def get_user_opportunities(self, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve cached opportunity results for a user.
        
        Returns:
            Dict with keys: eligible, near_eligible, ineligible, computed_at
            or None if no cached results exist
        """
        ...

    # --- Scheme Chunks (RAG) ---

    @abc.abstractmethod
    def save_scheme_chunk(
        self,
        scheme_id: str,
        chunk_id: str,
        text: str,
        embedding: List[float],
        section: str = "",
    ) -> None:
        """
        Persist a scheme document chunk with its embedding.
        
        Args:
            scheme_id: Scheme identifier
            chunk_id: Unique chunk identifier
            text: Chunk text content
            embedding: Embedding vector
            section: Section name (e.g., 'eligibility', 'documents')
        """
        ...

    @abc.abstractmethod
    def get_scheme_chunks(
        self, scheme_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Retrieve scheme chunks, optionally filtered by scheme_id.
        
        Args:
            scheme_id: Optional scheme filter
        
        Returns:
            List of chunks with embeddings
        """
        ...

    @abc.abstractmethod
    def delete_scheme_chunks(self, scheme_id: str) -> None:
        """
        Delete all chunks for a scheme (for reindexing).
        
        Args:
            scheme_id: Scheme identifier
        """
        ...

    # --- Offline Sync Queue ---

    @abc.abstractmethod
    def save_offline_operation(self, operation: Dict[str, Any]) -> None:
        """
        Save an operation to the offline sync queue.
        
        Args:
            operation: SyncOperation dict with operation_id, entity_type, etc.
        """
        ...

    @abc.abstractmethod
    def get_pending_operations(self) -> List[Dict[str, Any]]:
        """
        Retrieve all pending sync operations.
        
        Returns:
            List of SyncOperation dicts with status=PENDING
        """
        ...

    @abc.abstractmethod
    def get_failed_operations(self) -> List[Dict[str, Any]]:
        """
        Retrieve all failed sync operations.
        
        Returns:
            List of SyncOperation dicts with status=FAILED
        """
        ...

    @abc.abstractmethod
    def mark_operation_synced(self, operation_id: str) -> None:
        """
        Mark an operation as successfully synced.
        
        Args:
            operation_id: Operation identifier
        """
        ...

    @abc.abstractmethod
    def mark_operation_failed(self, operation_id: str, error_message: str) -> None:
        """
        Mark an operation as failed after max retries.
        
        Args:
            operation_id: Operation identifier
            error_message: Reason for failure
        """
        ...

    @abc.abstractmethod
    def increment_operation_retry(self, operation_id: str) -> None:
        """
        Increment the retry count for an operation.
        
        Args:
            operation_id: Operation identifier
        """
        ...

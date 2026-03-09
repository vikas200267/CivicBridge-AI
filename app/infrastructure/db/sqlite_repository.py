"""
CivicBridge AI — SQLite Repository
Default local-dev data store. Creates tables on init.
Stores JSON blobs for flexible schema matching DynamoDB patterns.
"""
from __future__ import annotations

import json
import sqlite3
import os
from typing import Any, Dict, List, Optional

from app.infrastructure.db.repository import Repository


class SQLiteRepository(Repository):
    """SQLite implementation of the Repository interface."""

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            db_path = os.environ.get("SQLITE_DB_PATH", "civicbridge.db")
        self.db_path = db_path
        # For in-memory databases, keep a persistent connection
        self._persistent_conn = None
        if db_path == ":memory:":
            self._persistent_conn = sqlite3.connect(":memory:")
            self._persistent_conn.row_factory = sqlite3.Row
        self._init_tables()

    def _get_conn(self) -> sqlite3.Connection:
        # Use persistent connection for in-memory databases
        if self._persistent_conn is not None:
            return self._persistent_conn
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _close_conn(self, conn: sqlite3.Connection) -> None:
        """Close connection only if not using persistent connection."""
        if self._persistent_conn is None:
            conn.close()

    def _init_tables(self) -> None:
        conn = self._get_conn()
        try:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS applications (
                    application_id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    scheme_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'draft',
                    data JSON NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS consent_records (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    purpose TEXT NOT NULL,
                    granted INTEGER NOT NULL DEFAULT 1,
                    timestamp TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_type TEXT NOT NULL,
                    entity_id TEXT,
                    data JSON NOT NULL DEFAULT '{}',
                    timestamp TEXT NOT NULL,
                    actor TEXT
                );

                CREATE TABLE IF NOT EXISTS user_opportunity_cache (
                    user_id TEXT PRIMARY KEY,
                    data JSON NOT NULL DEFAULT '{}',
                    computed_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS scheme_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    scheme_id TEXT NOT NULL,
                    text TEXT NOT NULL,
                    embedding JSON NOT NULL,
                    section TEXT DEFAULT '',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS offline_operations (
                    operation_id TEXT PRIMARY KEY,
                    entity_type TEXT NOT NULL,
                    operation_type TEXT NOT NULL,
                    entity_id TEXT NOT NULL,
                    payload JSON NOT NULL DEFAULT '{}',
                    timestamp TEXT NOT NULL,
                    retry_count INTEGER NOT NULL DEFAULT 0,
                    status TEXT NOT NULL DEFAULT 'pending',
                    error_message TEXT,
                    user_id TEXT
                );

                -- Performance-optimized indexes
                CREATE INDEX IF NOT EXISTS idx_app_user ON applications(user_id);
                CREATE INDEX IF NOT EXISTS idx_app_user_status ON applications(user_id, status);
                CREATE INDEX IF NOT EXISTS idx_app_user_created ON applications(user_id, created_at DESC);
                CREATE INDEX IF NOT EXISTS idx_app_status ON applications(status);
                
                CREATE INDEX IF NOT EXISTS idx_consent_user ON consent_records(user_id);
                CREATE INDEX IF NOT EXISTS idx_consent_timestamp ON consent_records(timestamp DESC);
                
                CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log(entity_id);
                CREATE INDEX IF NOT EXISTS idx_audit_type ON audit_log(event_type);
                CREATE INDEX IF NOT EXISTS idx_audit_timestamp ON audit_log(timestamp DESC);
                
                CREATE INDEX IF NOT EXISTS idx_opportunity_user ON user_opportunity_cache(user_id);
                CREATE INDEX IF NOT EXISTS idx_opportunity_computed ON user_opportunity_cache(computed_at DESC);
                
                CREATE INDEX IF NOT EXISTS idx_chunk_scheme ON scheme_chunks(scheme_id);
                CREATE INDEX IF NOT EXISTS idx_chunk_scheme_section ON scheme_chunks(scheme_id, section);
                
                CREATE INDEX IF NOT EXISTS idx_offline_status ON offline_operations(status);
                CREATE INDEX IF NOT EXISTS idx_offline_user ON offline_operations(user_id);
                CREATE INDEX IF NOT EXISTS idx_offline_timestamp ON offline_operations(timestamp ASC);
                CREATE INDEX IF NOT EXISTS idx_offline_user_status ON offline_operations(user_id, status);
            """)
            conn.commit()
        finally:
            self._close_conn(conn)

    # --- Applications ---

    def save_application(self, application: Dict[str, Any]) -> None:
        conn = self._get_conn()
        try:
            conn.execute(
                """INSERT OR REPLACE INTO applications
                   (application_id, user_id, scheme_id, status, data, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    application["application_id"],
                    application["user_id"],
                    application["scheme_id"],
                    application.get("status", "draft"),
                    json.dumps(application),
                    application.get("created_at", ""),
                ),
            )
            conn.commit()
        finally:
            if self._persistent_conn is None:
                self._close_conn(conn)

    def get_application(self, application_id: str) -> Optional[Dict[str, Any]]:
        conn = self._get_conn()
        try:
            row = conn.execute(
                "SELECT data FROM applications WHERE application_id = ?",
                (application_id,),
            ).fetchone()
            if row is None:
                return None
            return json.loads(row["data"])
        finally:
            self._close_conn(conn)

    def update_application(self, application_id: str, updates: Dict[str, Any]) -> None:
        existing = self.get_application(application_id)
        if existing is None:
            raise ValueError(f"Application {application_id} not found")
        existing.update(updates)
        self.save_application(existing)

    def list_applications(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        conn = self._get_conn()
        try:
            if user_id:
                rows = conn.execute(
                    "SELECT data FROM applications WHERE user_id = ? ORDER BY created_at DESC",
                    (user_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT data FROM applications ORDER BY created_at DESC"
                ).fetchall()
            return [json.loads(row["data"]) for row in rows]
        finally:
            self._close_conn(conn)

    # --- Consent ---

    def save_consent(self, consent: Dict[str, Any]) -> None:
        conn = self._get_conn()
        try:
            conn.execute(
                """INSERT INTO consent_records (user_id, purpose, granted, timestamp)
                   VALUES (?, ?, ?, ?)""",
                (
                    consent["user_id"],
                    consent["purpose"],
                    1 if consent.get("granted", True) else 0,
                    consent.get("timestamp", ""),
                ),
            )
            conn.commit()
        finally:
            self._close_conn(conn)

    def get_consents(self, user_id: str) -> List[Dict[str, Any]]:
        conn = self._get_conn()
        try:
            rows = conn.execute(
                "SELECT user_id, purpose, granted, timestamp FROM consent_records WHERE user_id = ? ORDER BY timestamp DESC",
                (user_id,),
            ).fetchall()
            return [
                {
                    "user_id": row["user_id"],
                    "purpose": row["purpose"],
                    "granted": bool(row["granted"]),
                    "timestamp": row["timestamp"],
                }
                for row in rows
            ]
        finally:
            self._close_conn(conn)

    # --- Audit ---

    def save_audit(self, audit: Dict[str, Any]) -> None:
        conn = self._get_conn()
        try:
            conn.execute(
                """INSERT INTO audit_log (event_type, entity_id, data, timestamp, actor)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    audit.get("event_type", ""),
                    audit.get("entity_id", ""),
                    json.dumps(audit.get("data", {})),
                    audit.get("timestamp", ""),
                    audit.get("actor", "system"),
                ),
            )
            conn.commit()
        finally:
            self._close_conn(conn)

    # --- Opportunity Cache ---

    def save_user_opportunities(
        self, user_id: str, opportunities: Dict[str, Any]
    ) -> None:
        """Save computed opportunity results for a user."""
        from datetime import datetime, timezone
        
        conn = self._get_conn()
        try:
            computed_at = datetime.now(timezone.utc).isoformat()
            data = {
                **opportunities,
                "computed_at": computed_at,
            }
            conn.execute(
                """INSERT OR REPLACE INTO user_opportunity_cache
                   (user_id, data, computed_at)
                   VALUES (?, ?, ?)""",
                (user_id, json.dumps(data), computed_at),
            )
            conn.commit()
        finally:
            self._close_conn(conn)

    def get_user_opportunities(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve cached opportunity results for a user."""
        conn = self._get_conn()
        try:
            row = conn.execute(
                "SELECT data FROM user_opportunity_cache WHERE user_id = ?",
                (user_id,),
            ).fetchone()
            if row is None:
                return None
            return json.loads(row["data"])
        finally:
            self._close_conn(conn)

    # --- Scheme Chunks (RAG) ---

    def save_scheme_chunk(
        self,
        scheme_id: str,
        chunk_id: str,
        text: str,
        embedding: List[float],
        section: str = "",
    ) -> None:
        """Save a scheme document chunk with its embedding."""
        from datetime import datetime, timezone
        
        conn = self._get_conn()
        try:
            created_at = datetime.now(timezone.utc).isoformat()
            conn.execute(
                """INSERT OR REPLACE INTO scheme_chunks
                   (chunk_id, scheme_id, text, embedding, section, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    chunk_id,
                    scheme_id,
                    text,
                    json.dumps(embedding),
                    section,
                    created_at,
                ),
            )
            conn.commit()
        finally:
            self._close_conn(conn)

    def get_scheme_chunks(
        self, scheme_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieve scheme chunks, optionally filtered by scheme_id."""
        conn = self._get_conn()
        try:
            if scheme_id:
                rows = conn.execute(
                    """SELECT chunk_id, scheme_id, text, embedding, section
                       FROM scheme_chunks WHERE scheme_id = ?""",
                    (scheme_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """SELECT chunk_id, scheme_id, text, embedding, section
                       FROM scheme_chunks"""
                ).fetchall()
            
            return [
                {
                    "chunk_id": row["chunk_id"],
                    "scheme_id": row["scheme_id"],
                    "text": row["text"],
                    "embedding": json.loads(row["embedding"]),
                    "section": row["section"],
                }
                for row in rows
            ]
        finally:
            self._close_conn(conn)

    def delete_scheme_chunks(self, scheme_id: str) -> None:
        """Delete all chunks for a scheme."""
        conn = self._get_conn()
        try:
            conn.execute(
                "DELETE FROM scheme_chunks WHERE scheme_id = ?",
                (scheme_id,),
            )
            conn.commit()
        finally:
            self._close_conn(conn)

    # --- Offline Sync Queue ---

    def save_offline_operation(self, operation: Dict[str, Any]) -> None:
        """Save an operation to the offline sync queue."""
        conn = self._get_conn()
        try:
            conn.execute(
                """INSERT OR REPLACE INTO offline_operations
                   (operation_id, entity_type, operation_type, entity_id, payload,
                    timestamp, retry_count, status, error_message, user_id)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    operation["operation_id"],
                    operation["entity_type"].value if hasattr(operation["entity_type"], "value") else operation["entity_type"],
                    operation["operation_type"].value if hasattr(operation["operation_type"], "value") else operation["operation_type"],
                    operation["entity_id"],
                    json.dumps(operation.get("payload", {})),
                    operation.get("timestamp", ""),
                    operation.get("retry_count", 0),
                    operation.get("status", "pending").value if hasattr(operation.get("status", "pending"), "value") else operation.get("status", "pending"),
                    operation.get("error_message"),
                    operation.get("user_id"),
                ),
            )
            conn.commit()
        finally:
            self._close_conn(conn)

    def get_pending_operations(self) -> List[Dict[str, Any]]:
        """Retrieve all pending sync operations."""
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """SELECT operation_id, entity_type, operation_type, entity_id,
                          payload, timestamp, retry_count, status, error_message, user_id
                   FROM offline_operations
                   WHERE status = 'pending'
                   ORDER BY timestamp ASC"""
            ).fetchall()
            
            return [
                {
                    "operation_id": row["operation_id"],
                    "entity_type": row["entity_type"],
                    "operation_type": row["operation_type"],
                    "entity_id": row["entity_id"],
                    "payload": json.loads(row["payload"]),
                    "timestamp": row["timestamp"],
                    "retry_count": row["retry_count"],
                    "status": row["status"],
                    "error_message": row["error_message"],
                    "user_id": row["user_id"],
                }
                for row in rows
            ]
        finally:
            self._close_conn(conn)

    def get_failed_operations(self) -> List[Dict[str, Any]]:
        """Retrieve all failed sync operations."""
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """SELECT operation_id, entity_type, operation_type, entity_id,
                          payload, timestamp, retry_count, status, error_message, user_id
                   FROM offline_operations
                   WHERE status = 'failed'
                   ORDER BY timestamp DESC"""
            ).fetchall()
            
            return [
                {
                    "operation_id": row["operation_id"],
                    "entity_type": row["entity_type"],
                    "operation_type": row["operation_type"],
                    "entity_id": row["entity_id"],
                    "payload": json.loads(row["payload"]),
                    "timestamp": row["timestamp"],
                    "retry_count": row["retry_count"],
                    "status": row["status"],
                    "error_message": row["error_message"],
                    "user_id": row["user_id"],
                }
                for row in rows
            ]
        finally:
            self._close_conn(conn)

    def mark_operation_synced(self, operation_id: str) -> None:
        """Mark an operation as successfully synced."""
        conn = self._get_conn()
        try:
            conn.execute(
                """UPDATE offline_operations
                   SET status = 'synced'
                   WHERE operation_id = ?""",
                (operation_id,),
            )
            conn.commit()
        finally:
            self._close_conn(conn)

    def mark_operation_failed(self, operation_id: str, error_message: str) -> None:
        """Mark an operation as failed after max retries."""
        conn = self._get_conn()
        try:
            conn.execute(
                """UPDATE offline_operations
                   SET status = 'failed', error_message = ?
                   WHERE operation_id = ?""",
                (error_message, operation_id),
            )
            conn.commit()
        finally:
            self._close_conn(conn)

    def increment_operation_retry(self, operation_id: str) -> None:
        """Increment the retry count for an operation."""
        conn = self._get_conn()
        try:
            conn.execute(
                """UPDATE offline_operations
                   SET retry_count = retry_count + 1
                   WHERE operation_id = ?""",
                (operation_id,),
            )
            conn.commit()
        finally:
            self._close_conn(conn)

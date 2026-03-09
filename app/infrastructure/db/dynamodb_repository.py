"""
CivicBridge AI — DynamoDB Repository
AWS production data store using single-table design pattern.
PK/SK patterns: APP#<id>/META, USER#<id>/CONSENT#<ts>, AUDIT#<id>/EVENT#<ts>
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import boto3
from botocore.exceptions import ClientError

from app.infrastructure.db.repository import Repository


class DynamoDBRepository(Repository):
    """DynamoDB implementation of the Repository interface (single-table design)."""

    def __init__(self, table_name: Optional[str] = None, region: Optional[str] = None):
        self.table_name = table_name or os.environ.get("DYNAMODB_TABLE", "CivicBridgeTable")
        region = region or os.environ.get("AWS_REGION", "us-east-1")
        self._dynamodb = boto3.resource("dynamodb", region_name=region)
        self._table = self._dynamodb.Table(self.table_name)

    # --- Applications ---

    def save_application(self, application: Dict[str, Any]) -> None:
        app_id = application["application_id"]
        self._table.put_item(
            Item={
                "PK": f"APP#{app_id}",
                "SK": "META",
                **{k: _serialize(v) for k, v in application.items()},
            }
        )

    def get_application(self, application_id: str) -> Optional[Dict[str, Any]]:
        try:
            response = self._table.get_item(
                Key={"PK": f"APP#{application_id}", "SK": "META"}
            )
            item = response.get("Item")
            if item is None:
                return None
            return _clean_dynamo_item(item)
        except ClientError:
            return None

    def update_application(self, application_id: str, updates: Dict[str, Any]) -> None:
        existing = self.get_application(application_id)
        if existing is None:
            raise ValueError(f"Application {application_id} not found")
        existing.update(updates)
        self.save_application(existing)

    def list_applications(self, user_id: Optional[str] = None) -> List[Dict[str, Any]]:
        # Note: In a production system, this would use a GSI on user_id.
        # For the MVP, we scan (acceptable for demo scale).
        scan_kwargs: Dict[str, Any] = {
            "FilterExpression": "begins_with(PK, :prefix) AND SK = :sk",
            "ExpressionAttributeValues": {":prefix": "APP#", ":sk": "META"},
        }
        if user_id:
            scan_kwargs["FilterExpression"] += " AND user_id = :uid"
            scan_kwargs["ExpressionAttributeValues"][":uid"] = user_id

        response = self._table.scan(**scan_kwargs)
        return [_clean_dynamo_item(item) for item in response.get("Items", [])]

    # --- Consent ---

    def save_consent(self, consent: Dict[str, Any]) -> None:
        user_id = consent["user_id"]
        timestamp = consent.get("timestamp", datetime.now(timezone.utc).isoformat())
        self._table.put_item(
            Item={
                "PK": f"USER#{user_id}",
                "SK": f"CONSENT#{timestamp}",
                "user_id": user_id,
                "purpose": consent.get("purpose", ""),
                "granted": consent.get("granted", True),
                "timestamp": timestamp,
            }
        )

    def get_consents(self, user_id: str) -> List[Dict[str, Any]]:
        response = self._table.query(
            KeyConditionExpression="PK = :pk AND begins_with(SK, :sk_prefix)",
            ExpressionAttributeValues={
                ":pk": f"USER#{user_id}",
                ":sk_prefix": "CONSENT#",
            },
        )
        return [_clean_dynamo_item(item) for item in response.get("Items", [])]

    # --- Audit ---

    def save_audit(self, audit: Dict[str, Any]) -> None:
        entity_id = audit.get("entity_id", "SYSTEM")
        timestamp = audit.get("timestamp", datetime.now(timezone.utc).isoformat())
        self._table.put_item(
            Item={
                "PK": f"AUDIT#{entity_id}",
                "SK": f"EVENT#{timestamp}",
                **{k: _serialize(v) for k, v in audit.items()},
            }
        )

    # --- Opportunity Cache ---

    def save_user_opportunities(
        self, user_id: str, opportunities: Dict[str, Any]
    ) -> None:
        """Save computed opportunity results for a user."""
        computed_at = datetime.now(timezone.utc).isoformat()
        data = {
            **opportunities,
            "computed_at": computed_at,
        }
        self._table.put_item(
            Item={
                "PK": f"USER#{user_id}",
                "SK": "OPPORTUNITY#LATEST",
                "user_id": user_id,
                "data": json.dumps(data),
                "computed_at": computed_at,
            }
        )

    def get_user_opportunities(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve cached opportunity results for a user."""
        try:
            response = self._table.get_item(
                Key={"PK": f"USER#{user_id}", "SK": "OPPORTUNITY#LATEST"}
            )
            item = response.get("Item")
            if item is None:
                return None
            # Deserialize the data field
            data_str = item.get("data", "{}")
            return json.loads(data_str) if isinstance(data_str, str) else data_str
        except ClientError:
            return None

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
        self._table.put_item(
            Item={
                "PK": f"SCHEME#{scheme_id}",
                "SK": f"CHUNK#{chunk_id}",
                "chunk_id": chunk_id,
                "scheme_id": scheme_id,
                "text": text,
                "embedding": json.dumps(embedding),  # Store as JSON string
                "section": section,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
        )

    def get_scheme_chunks(
        self, scheme_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retrieve scheme chunks, optionally filtered by scheme_id."""
        if scheme_id:
            # Query specific scheme
            response = self._table.query(
                KeyConditionExpression="PK = :pk AND begins_with(SK, :sk_prefix)",
                ExpressionAttributeValues={
                    ":pk": f"SCHEME#{scheme_id}",
                    ":sk_prefix": "CHUNK#",
                },
            )
        else:
            # Scan all chunks (expensive, use with caution)
            response = self._table.scan(
                FilterExpression="begins_with(PK, :prefix) AND begins_with(SK, :sk_prefix)",
                ExpressionAttributeValues={
                    ":prefix": "SCHEME#",
                    ":sk_prefix": "CHUNK#",
                },
            )
        
        chunks = []
        for item in response.get("Items", []):
            embedding_str = item.get("embedding", "[]")
            chunks.append({
                "chunk_id": item.get("chunk_id", ""),
                "scheme_id": item.get("scheme_id", ""),
                "text": item.get("text", ""),
                "embedding": json.loads(embedding_str) if isinstance(embedding_str, str) else embedding_str,
                "section": item.get("section", ""),
            })
        
        return chunks

    def delete_scheme_chunks(self, scheme_id: str) -> None:
        """Delete all chunks for a scheme."""
        # Query all chunks for the scheme
        response = self._table.query(
            KeyConditionExpression="PK = :pk AND begins_with(SK, :sk_prefix)",
            ExpressionAttributeValues={
                ":pk": f"SCHEME#{scheme_id}",
                ":sk_prefix": "CHUNK#",
            },
        )
        
        # Delete each chunk
        for item in response.get("Items", []):
            self._table.delete_item(
                Key={
                    "PK": item["PK"],
                    "SK": item["SK"],
                }
            )

    # --- Offline Sync Queue ---

    def save_offline_operation(self, operation: Dict[str, Any]) -> None:
        """Save an operation to the offline sync queue."""
        operation_id = operation["operation_id"]
        self._table.put_item(
            Item={
                "PK": f"SYNC#{operation_id}",
                "SK": "OPERATION",
                **{k: _serialize(v) for k, v in operation.items()},
            }
        )

    def get_pending_operations(self) -> List[Dict[str, Any]]:
        """Retrieve all pending sync operations."""
        response = self._table.scan(
            FilterExpression="begins_with(PK, :prefix) AND SK = :sk AND #status = :status",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":prefix": "SYNC#",
                ":sk": "OPERATION",
                ":status": "PENDING",
            },
        )
        return [_clean_dynamo_item(item) for item in response.get("Items", [])]

    def get_failed_operations(self) -> List[Dict[str, Any]]:
        """Retrieve all failed sync operations."""
        response = self._table.scan(
            FilterExpression="begins_with(PK, :prefix) AND SK = :sk AND #status = :status",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":prefix": "SYNC#",
                ":sk": "OPERATION",
                ":status": "FAILED",
            },
        )
        return [_clean_dynamo_item(item) for item in response.get("Items", [])]

    def mark_operation_synced(self, operation_id: str) -> None:
        """Mark an operation as successfully synced."""
        self._table.update_item(
            Key={"PK": f"SYNC#{operation_id}", "SK": "OPERATION"},
            UpdateExpression="SET #status = :status, synced_at = :synced_at",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":status": "SYNCED",
                ":synced_at": datetime.now(timezone.utc).isoformat(),
            },
        )

    def mark_operation_failed(self, operation_id: str, error_message: str) -> None:
        """Mark an operation as failed after max retries."""
        self._table.update_item(
            Key={"PK": f"SYNC#{operation_id}", "SK": "OPERATION"},
            UpdateExpression="SET #status = :status, error_message = :error",
            ExpressionAttributeNames={"#status": "status"},
            ExpressionAttributeValues={
                ":status": "FAILED",
                ":error": error_message,
            },
        )

    def increment_operation_retry(self, operation_id: str) -> None:
        """Increment the retry count for an operation."""
        self._table.update_item(
            Key={"PK": f"SYNC#{operation_id}", "SK": "OPERATION"},
            UpdateExpression="SET retry_count = if_not_exists(retry_count, :zero) + :inc",
            ExpressionAttributeValues={
                ":zero": 0,
                ":inc": 1,
            },
        )


def _serialize(value: Any) -> Any:
    """Convert Python values to DynamoDB-safe types."""
    if isinstance(value, (dict, list)):
        return json.dumps(value) if not isinstance(value, str) else value
    return value


def _clean_dynamo_item(item: Dict[str, Any]) -> Dict[str, Any]:
    """Remove PK/SK from returned items and deserialize JSON strings."""
    cleaned = {}
    for k, v in item.items():
        if k in ("PK", "SK"):
            continue
        if isinstance(v, str):
            try:
                parsed = json.loads(v)
                if isinstance(parsed, (dict, list)):
                    cleaned[k] = parsed
                    continue
            except (json.JSONDecodeError, TypeError):
                pass
        cleaned[k] = v
    return cleaned

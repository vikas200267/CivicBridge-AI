"""
CivicBridge AI — Event Validation (Zero-Trust)
Internal event signature validation, origin verification,
and schema validation before processing.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

EVENT_SIGNING_SECRET = os.environ.get(
    "EVENT_SIGNING_SECRET",
    "civicbridge-event-signing-secret-change-in-production",
)

# Allowed event publishers (origin whitelist)
ALLOWED_ORIGINS: Set[str] = {
    "application_service",
    "crisis_service",
    "eligibility_service",
    "translation_service",
    "opportunity_service",
    "system",
    "admin",
}

# Allowed event types
ALLOWED_EVENT_TYPES: Set[str] = {
    "APPLICATION_CREATED",
    "APPLICATION_STATUS_CHANGED",
    "CRISIS_ACTIVATED",
    "CRISIS_DEACTIVATED",
    "CONSENT_LOGGED",
    "STATE_TRANSITION",
    "PROFILE_UPDATED",
    "SCHEME_ADDED",
    "OPPORTUNITY_RECOMPUTED",
    "NOTIFICATION_READY",
    "SYNC_COMPLETED",
}

# Event schemas: event_type -> required fields
EVENT_SCHEMAS: Dict[str, Set[str]] = {
    "APPLICATION_CREATED": {"application_id", "user_id", "scheme_id"},
    "APPLICATION_STATUS_CHANGED": {"application_id", "old_status", "new_status"},
    "CRISIS_ACTIVATED": {"region", "crisis_type"},
    "CRISIS_DEACTIVATED": {"region"},
    "CONSENT_LOGGED": {"user_id", "purpose", "granted"},
    "STATE_TRANSITION": {"entity_id", "old_status", "new_status"},
    "PROFILE_UPDATED": {"user_id", "user_profile"},
    "SCHEME_ADDED": {"scheme_id"},
    "OPPORTUNITY_RECOMPUTED": {"user_id", "eligible_count", "near_eligible_count"},
    "NOTIFICATION_READY": {"user_id", "notification_type"},
    "SYNC_COMPLETED": {"processed", "succeeded", "failed"},
}


# ---------------------------------------------------------------------------
# Event Signing
# ---------------------------------------------------------------------------

def sign_event(event_type: str, data: Dict[str, Any]) -> str:
    """
    Generate HMAC-SHA256 signature for an event.
    Signs: event_type + entity_id + timestamp
    """
    entity_id = data.get("application_id", data.get("entity_id", ""))
    timestamp = data.get("timestamp", datetime.now(timezone.utc).isoformat())
    payload = f"{event_type}:{entity_id}:{timestamp}"
    return hmac.new(
        EVENT_SIGNING_SECRET.encode("utf-8"),
        payload.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def verify_event_signature(
    event_type: str, data: Dict[str, Any], signature: str
) -> bool:
    """Verify an event's HMAC-SHA256 signature."""
    expected = sign_event(event_type, data)
    return hmac.compare_digest(expected, signature)


# ---------------------------------------------------------------------------
# Origin Verification
# ---------------------------------------------------------------------------

def verify_origin(origin: str) -> bool:
    """Check if the event origin is in the allowed publishers whitelist."""
    return origin in ALLOWED_ORIGINS


# ---------------------------------------------------------------------------
# Schema Validation
# ---------------------------------------------------------------------------

def validate_event_schema(event_type: str, data: Dict[str, Any]) -> List[str]:
    """
    Validate event data against its schema.
    Returns list of validation errors (empty if valid).
    """
    errors = []

    # Check event type is known
    if event_type not in ALLOWED_EVENT_TYPES:
        errors.append(f"Unknown event type: {event_type}")
        return errors

    # Check required fields
    required = EVENT_SCHEMAS.get(event_type, set())
    missing = required - set(data.keys())
    if missing:
        errors.append(f"Missing required fields: {missing}")

    return errors


# ---------------------------------------------------------------------------
# Combined Validation
# ---------------------------------------------------------------------------

class EventValidationError(Exception):
    """Raised when event validation fails."""
    pass


def validate_event(
    event_type: str,
    data: Dict[str, Any],
    origin: str = "system",
    signature: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Full event validation pipeline:
    1. Verify origin
    2. Validate schema
    3. Verify signature (if provided)
    4. Add validation metadata
    
    Returns validated data with metadata.
    Raises EventValidationError on failure.
    """
    # Origin check
    if not verify_origin(origin):
        raise EventValidationError(
            f"Unauthorized event origin: '{origin}'"
        )

    # Schema validation
    errors = validate_event_schema(event_type, data)
    if errors:
        raise EventValidationError(
            f"Event schema validation failed: {'; '.join(errors)}"
        )

    # Signature verification (if provided)
    if signature is not None:
        if not verify_event_signature(event_type, data, signature):
            raise EventValidationError("Event signature verification failed")

    # Add validation metadata
    validated_data = dict(data)
    validated_data["_validated"] = True
    validated_data["_origin"] = origin
    validated_data["_validated_at"] = datetime.now(timezone.utc).isoformat()

    return validated_data


def create_signed_event(
    event_type: str,
    data: Dict[str, Any],
    origin: str = "system",
) -> Dict[str, Any]:
    """
    Create a signed event ready for publishing.
    Adds timestamp, origin, and HMAC signature.
    """
    event_data = dict(data)
    event_data["timestamp"] = datetime.now(timezone.utc).isoformat()
    event_data["_origin"] = origin
    event_data["_signature"] = sign_event(event_type, event_data)
    return event_data

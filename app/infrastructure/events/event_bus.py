"""
CivicBridge AI — Event Bus (Zero-Trust Hardened)
In-process publish/subscribe event system with security validation.
Handlers for APPLICATION_CREATED trigger notification + audit writes.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from app.security.event_validation import (
    EventValidationError,
    create_signed_event,
    validate_event,
    ALLOWED_EVENT_TYPES,
)

logger = logging.getLogger(__name__)

# Type alias for event handlers
EventHandler = Callable[[str, Dict[str, Any]], None]


class EventBus:
    """In-process pub/sub event bus with Zero-Trust validation."""

    def __init__(self):
        self._handlers: Dict[str, List[EventHandler]] = {}

    def subscribe(self, event_type: str, handler: EventHandler) -> None:
        """Register a handler for an event type."""
        if event_type not in ALLOWED_EVENT_TYPES:
            logger.warning(f"Subscribing to unknown event type: {event_type}")
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)
        logger.info(f"Handler {handler.__name__} subscribed to {event_type}")

    def publish(
        self,
        event_type: str,
        data: Dict[str, Any],
        origin: str = "system",
    ) -> None:
        """
        Publish an event with security validation.
        
        Validates:
        1. Event origin is in allowed publishers whitelist
        2. Event schema matches expected format
        3. Signs the event for integrity verification
        """
        # Preserve internal fields that shouldn't be validated
        repository = data.pop("_repository", None)
        
        try:
            # Create signed event
            signed_data = create_signed_event(event_type, data, origin)
            
            # Validate the event
            validated_data = validate_event(
                event_type=event_type,
                data=signed_data,
                origin=origin,
                signature=signed_data.get("_signature"),
            )
        except EventValidationError as e:
            logger.error(f"Event validation failed for {event_type}: {e}")
            return

        # Restore internal fields
        if repository is not None:
            validated_data["_repository"] = repository

        # Dispatch to handlers
        handlers = self._handlers.get(event_type, [])
        logger.info(
            f"Publishing {event_type} to {len(handlers)} handlers "
            f"[origin={origin}, validated=True]"
        )
        for handler in handlers:
            try:
                handler(event_type, validated_data)
            except Exception as e:
                logger.error(f"Handler {handler.__name__} failed for {event_type}: {e}")


# ---------------------------------------------------------------------------
# Default handlers
# ---------------------------------------------------------------------------


def notification_handler(event_type: str, data: Dict[str, Any]) -> None:
    """Log a notification when an application is created."""
    app_id = data.get("application_id", "unknown")
    user_id = data.get("user_id", "unknown")
    scheme_id = data.get("scheme_id", "unknown")
    logger.info(
        f"[NOTIFICATION] Application {app_id} created for user {user_id} "
        f"on scheme {scheme_id}"
    )


def audit_handler(event_type: str, data: Dict[str, Any]) -> None:
    """Write an audit record when an application event occurs."""
    from app.infrastructure.db.repository import Repository
    from app.security.middleware import compute_audit_hash

    audit_record = {
        "event_type": event_type,
        "entity_id": data.get("application_id", "") or data.get("user_id", ""),
        "data": {
            k: v for k, v in data.items()
            if not k.startswith("_")  # Exclude internal fields from audit data
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "actor": data.get("user_id", "system"),
    }

    # Add tamper-evident hash
    audit_record["integrity_hash"] = compute_audit_hash(audit_record)

    # Try to get the repository from the data context
    repo = data.get("_repository")
    if repo and isinstance(repo, Repository):
        try:
            repo.save_audit(audit_record)
            logger.info(f"[AUDIT] Wrote audit record for {event_type}")
        except Exception as e:
            logger.error(f"[AUDIT] Failed to write audit: {e}")
    else:
        logger.info(f"[AUDIT] {event_type}: {audit_record}")


def profile_updated_handler(event_type: str, data: Dict[str, Any]) -> None:
    """
    Handle PROFILE_UPDATED event by triggering opportunity recomputation.
    
    This handler is called when a user profile changes.
    It triggers background recomputation of opportunities.
    """
    from app.services.opportunity_service import OpportunityService
    
    user_id = data.get("user_id")
    user_profile = data.get("user_profile")
    
    if not user_id or not user_profile:
        logger.warning(f"PROFILE_UPDATED event missing user_id or user_profile")
        return
    
    logger.info(f"[PROFILE_UPDATED] Triggering opportunity recompute for user {user_id}")
    
    # Get repository and event bus from context
    repo = data.get("_repository")
    event_bus = data.get("_event_bus")
    
    # Create service and recompute
    service = OpportunityService(repository=repo, event_bus=event_bus)
    try:
        service.recompute_for_user(user_id, user_profile)
        logger.info(f"[PROFILE_UPDATED] Recomputed opportunities for user {user_id}")
    except Exception as e:
        logger.error(f"[PROFILE_UPDATED] Failed to recompute for user {user_id}: {e}")


def scheme_added_handler(event_type: str, data: Dict[str, Any]) -> None:
    """
    Handle SCHEME_ADDED event by triggering opportunity recomputation for all users.
    
    For MVP: Only recompute for active users (users with recent activity).
    Production: Use Step Functions to orchestrate batch recomputation.
    """
    scheme_id = data.get("scheme_id")
    logger.info(f"[SCHEME_ADDED] New scheme {scheme_id} added - triggering recomputation")
    
    # For MVP, we log the event. In production, this would trigger:
    # 1. Query for active users
    # 2. Enqueue recomputation tasks
    # 3. Use Step Functions for orchestration
    logger.info(f"[SCHEME_ADDED] Would recompute for all active users (MVP: logged only)")


def crisis_activated_handler(event_type: str, data: Dict[str, Any]) -> None:
    """
    Handle CRISIS_ACTIVATED event by triggering priority opportunity recomputation.
    
    When crisis mode activates:
    1. Recompute opportunities for all users
    2. Prioritize emergency schemes
    3. Mark opportunities as priority=true
    """
    region = data.get("region", "unknown")
    crisis_type = data.get("crisis_type", "unknown")
    
    logger.info(
        f"[CRISIS_ACTIVATED] Crisis in {region} ({crisis_type}) - "
        f"triggering priority recomputation"
    )
    
    # For MVP, we log the event. In production, this would:
    # 1. Query users in affected region
    # 2. Trigger recomputation with prioritize_emergency=True
    # 3. Send high-priority notifications
    logger.info(f"[CRISIS_ACTIVATED] Would recompute with emergency priority (MVP: logged only)")


def opportunity_recomputed_handler(event_type: str, data: Dict[str, Any]) -> None:
    """
    Handle OPPORTUNITY_RECOMPUTED event by checking if notifications should be sent.
    
    Triggers NOTIFICATION_READY event if:
    - eligible_count increased, OR
    - new near-eligible opportunities unlocked
    
    Does NOT send SMS yet (Pinpoint integration later).
    Just simulates via event log.
    """
    user_id = data.get("user_id")
    eligible_count = data.get("eligible_count", 0)
    near_eligible_count = data.get("near_eligible_count", 0)
    
    logger.info(
        f"[OPPORTUNITY_RECOMPUTED] User {user_id}: "
        f"{eligible_count} eligible, {near_eligible_count} near-eligible"
    )
    
    # In production, we would:
    # 1. Compare with previous cached results
    # 2. Detect if counts increased
    # 3. Publish NOTIFICATION_READY if conditions met
    
    # For MVP, we simulate notification trigger
    if eligible_count > 0 or near_eligible_count > 0:
        logger.info(
            f"[NOTIFICATION_READY] Would notify user {user_id} about "
            f"{eligible_count} new opportunities (MVP: simulated)"
        )
        
        # Publish notification event
        event_bus = data.get("_event_bus")
        if event_bus:
            event_bus.publish(
                "NOTIFICATION_READY",
                {
                    "user_id": user_id,
                    "notification_type": "opportunity_update",
                    "eligible_count": eligible_count,
                    "near_eligible_count": near_eligible_count,
                },
                origin="opportunity_service",
            )


# ---------------------------------------------------------------------------
# Singleton event bus with default handlers
# ---------------------------------------------------------------------------

_default_bus: EventBus | None = None


def get_event_bus() -> EventBus:
    """Get or create the default event bus with standard handlers."""
    global _default_bus
    if _default_bus is None:
        _default_bus = EventBus()
        # Application events
        _default_bus.subscribe("APPLICATION_CREATED", notification_handler)
        _default_bus.subscribe("APPLICATION_CREATED", audit_handler)
        _default_bus.subscribe("APPLICATION_STATUS_CHANGED", audit_handler)
        
        # Crisis events
        _default_bus.subscribe("CRISIS_ACTIVATED", audit_handler)
        _default_bus.subscribe("CRISIS_ACTIVATED", crisis_activated_handler)
        _default_bus.subscribe("CRISIS_DEACTIVATED", audit_handler)
        
        # Opportunity events
        _default_bus.subscribe("PROFILE_UPDATED", profile_updated_handler)
        _default_bus.subscribe("PROFILE_UPDATED", audit_handler)
        _default_bus.subscribe("SCHEME_ADDED", scheme_added_handler)
        _default_bus.subscribe("SCHEME_ADDED", audit_handler)
        _default_bus.subscribe("OPPORTUNITY_RECOMPUTED", opportunity_recomputed_handler)
        _default_bus.subscribe("OPPORTUNITY_RECOMPUTED", audit_handler)
        
    return _default_bus

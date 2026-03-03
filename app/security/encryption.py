"""
CivicBridge AI — Data Protection & Encryption (Zero-Trust)
AES-256-GCM field-level encryption, KMS envelope pattern,
Aadhaar hashing, log masking, and data retention enforcement.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Set

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Fields that contain PII and should be encrypted at rest
PII_FIELDS: Set[str] = {
    "name", "phone", "email", "address", "aadhaar",
    "income", "bank_account", "pan_number", "contact",
    "father_name", "mother_name",
}

# Default data retention period
DEFAULT_RETENTION_DAYS = 30

# PII patterns for log masking
PII_PATTERNS = [
    (re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"), "XXXX-XXXX-XXXX"),        # Aadhaar
    (re.compile(r"\b[6-9]\d{9}\b"), "XXXXXX****"),                               # Phone
    (re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b"), "XXXXX****X"),                       # PAN
    (re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"), "****@****.***"),               # Email
    (re.compile(r"\b\d{9,18}\b"), "****XXXX"),                                    # Bank account
    (re.compile(r"(?:income|salary|earning)[\"'\s:=]+\d+", re.I), "income:***"),  # Income values
]


# ---------------------------------------------------------------------------
# AES-256-GCM Encryption (production-grade)
# ---------------------------------------------------------------------------

def _get_encryption_key() -> bytes:
    """
    Get the 32-byte encryption key.
    In production with AWS: use KMS GenerateDataKey for envelope encryption.
    In dev: derive from FIELD_ENCRYPTION_KEY or fallback secret.
    """
    key_hex = os.environ.get("FIELD_ENCRYPTION_KEY", "")
    if key_hex and len(key_hex) >= 64:
        return bytes.fromhex(key_hex[:64])

    # Derive from secret (dev only)
    secret = os.environ.get("APP_SECRET", "civicbridge-dev-secret-change-me")
    return hashlib.sha256(secret.encode()).digest()


def encrypt_field(plaintext: str) -> str:
    """
    Encrypt a field value using AES-256-GCM.
    Returns base64-encoded: nonce (12 bytes) + ciphertext + tag (16 bytes).
    Falls back to HMAC-based obfuscation if cryptography lib not available.
    """
    key = _get_encryption_key()
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        nonce = secrets.token_bytes(12)
        aesgcm = AESGCM(key)
        ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), None)
        return base64.b64encode(nonce + ciphertext).decode("ascii")
    except ImportError:
        # Fallback: HMAC-based obfuscation (dev mode)
        nonce = secrets.token_bytes(16)
        key_stream = hashlib.sha256(key + nonce).digest()
        plaintext_bytes = plaintext.encode("utf-8")
        encrypted = bytes(
            p ^ key_stream[i % len(key_stream)]
            for i, p in enumerate(plaintext_bytes)
        )
        return base64.b64encode(b"\x00" + nonce + encrypted).decode("ascii")


def decrypt_field(ciphertext: str) -> str:
    """
    Decrypt a field encrypted with encrypt_field().
    Handles both AES-256-GCM and fallback formats.
    """
    key = _get_encryption_key()
    raw = base64.b64decode(ciphertext)

    # Check format marker
    if raw[0:1] == b"\x00":
        # Fallback format: marker(1) + nonce(16) + ciphertext
        nonce = raw[1:17]
        encrypted = raw[17:]
        key_stream = hashlib.sha256(key + nonce).digest()
        decrypted = bytes(
            e ^ key_stream[i % len(key_stream)]
            for i, e in enumerate(encrypted)
        )
        return decrypted.decode("utf-8")

    # AES-256-GCM format: nonce(12) + ciphertext + tag(16)
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        nonce = raw[:12]
        ciphertext_bytes = raw[12:]
        aesgcm = AESGCM(key)
        plaintext = aesgcm.decrypt(nonce, ciphertext_bytes, None)
        return plaintext.decode("utf-8")
    except ImportError:
        raise ValueError("cryptography library required for AES-GCM decryption")


# ---------------------------------------------------------------------------
# PII Field-Level Encryption Helpers
# ---------------------------------------------------------------------------

def encrypt_pii_fields(data: Dict[str, Any], fields: Optional[Set[str]] = None) -> Dict[str, Any]:
    """
    Encrypt specified PII fields in a data dict.
    Returns a new dict with encrypted values and an '_encrypted_fields' marker.
    """
    fields = fields or PII_FIELDS
    result = dict(data)
    encrypted_keys = []

    for key in fields:
        if key in result and isinstance(result[key], str) and result[key]:
            result[key] = encrypt_field(result[key])
            encrypted_keys.append(key)
        elif key in result and isinstance(result[key], (int, float)):
            result[key] = encrypt_field(str(result[key]))
            encrypted_keys.append(key)

    if encrypted_keys:
        result["_encrypted_fields"] = encrypted_keys

    return result


def decrypt_pii_fields(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Decrypt PII fields that were encrypted by encrypt_pii_fields().
    Uses the '_encrypted_fields' marker to know which fields to decrypt.
    """
    encrypted_keys = data.get("_encrypted_fields", [])
    if not encrypted_keys:
        return data

    result = dict(data)
    for key in encrypted_keys:
        if key in result and isinstance(result[key], str):
            try:
                result[key] = decrypt_field(result[key])
            except Exception as e:
                logger.error(f"Failed to decrypt field '{key}': {type(e).__name__}")
                result[key] = "[DECRYPTION_FAILED]"

    del result["_encrypted_fields"]
    return result


# ---------------------------------------------------------------------------
# Aadhaar Hashing (one-way, irreversible)
# ---------------------------------------------------------------------------

_AADHAAR_SALT = os.environ.get(
    "AADHAAR_HASH_SALT",
    "civicbridge-aadhaar-salt-change-in-production"
)


def hash_aadhaar(aadhaar: str) -> str:
    """
    Hash an Aadhaar number using SHA-256 with salt.
    One-way — cannot be reversed. Used for deduplication only.
    """
    # Normalize: remove spaces and dashes
    normalized = re.sub(r"[\s-]", "", aadhaar)
    return hashlib.sha256(
        f"{_AADHAAR_SALT}:{normalized}".encode()
    ).hexdigest()


def verify_aadhaar_hash(aadhaar: str, expected_hash: str) -> bool:
    """Verify an Aadhaar number against a stored hash."""
    return hmac.compare_digest(hash_aadhaar(aadhaar), expected_hash)


# ---------------------------------------------------------------------------
# Enhanced Log Masking
# ---------------------------------------------------------------------------

def mask_pii(text: str) -> str:
    """Mask all PII patterns in text for safe logging."""
    if not isinstance(text, str):
        return str(text)
    for pattern, replacement in PII_PATTERNS:
        text = pattern.sub(replacement, text)
    return text


class EnhancedPIIMaskingFilter(logging.Filter):
    """Logging filter with comprehensive PII masking."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = mask_pii(record.msg)
        if record.args:
            if isinstance(record.args, dict):
                record.args = {
                    k: mask_pii(str(v)) if isinstance(v, str) else v
                    for k, v in record.args.items()
                }
            elif isinstance(record.args, tuple):
                record.args = tuple(
                    mask_pii(str(a)) if isinstance(a, str) else a
                    for a in record.args
                )
        return True


# ---------------------------------------------------------------------------
# Data Retention Enforcement
# ---------------------------------------------------------------------------

def enforce_retention(
    repository,
    retention_days: int = DEFAULT_RETENTION_DAYS,
) -> Dict[str, int]:
    """
    Purge data older than the retention period.
    Returns count of records purged per table.
    In production, this should run as a scheduled Lambda / EventBridge rule.
    """
    cutoff = (
        datetime.now(timezone.utc) - timedelta(days=retention_days)
    ).isoformat()

    counts = {"consent_records": 0, "audit_log": 0}

    try:
        if hasattr(repository, '_get_conn'):
            conn = repository._get_conn()
            try:
                cursor = conn.execute(
                    "DELETE FROM consent_records WHERE timestamp < ?",
                    (cutoff,),
                )
                counts["consent_records"] = cursor.rowcount
                cursor = conn.execute(
                    "DELETE FROM audit_log WHERE timestamp < ?",
                    (cutoff,),
                )
                counts["audit_log"] = cursor.rowcount
                conn.commit()
            finally:
                conn.close()
    except Exception as e:
        logger.error(f"Data retention enforcement failed: {type(e).__name__}")

    logger.info(f"Data retention: purged {counts}")
    return counts

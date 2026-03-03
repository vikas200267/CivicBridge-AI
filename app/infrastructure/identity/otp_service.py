"""
CivicBridge AI — Mock OTP Identity Service
Simulates Aadhaar-linked OTP verification for demo/sandbox.
No real Aadhaar or eKYC calls are made.
"""
from __future__ import annotations

import logging
import os
from typing import Dict

logger = logging.getLogger(__name__)

MOCK_OTP = "123456"


class OTPService:
    """Mock OTP service for identity verification."""

    def send_otp(self, phone: str) -> Dict[str, str]:
        """
        Send OTP to phone number.
        In mock mode, logs the OTP server-side only — never returns it to the client.
        """
        masked_phone = phone[-4:].rjust(len(phone), '*')
        logger.info(f"[MOCK OTP] Sent OTP to {masked_phone}")
        # OTP is intentionally NOT included in the response — security best practice
        return {
            "status": "sent",
            "phone": masked_phone,
            "message": "OTP sent successfully",
        }

    def verify_otp(self, phone: str, code: str) -> bool:
        """
        Verify OTP code.
        In mock mode, returns True when code matches the mock OTP.
        """
        verified = code == MOCK_OTP
        masked_phone = phone[-4:].rjust(len(phone), '*')
        logger.info(
            f"[MOCK OTP] Verification for {masked_phone}: "
            f"{'SUCCESS' if verified else 'FAILED'}"
        )
        return verified

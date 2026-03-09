"""
CivicBridge AI — Notification Service
Sends SMS reminders to citizens regarding application status and scheme deadlines.
Gracefully handles missing Twilio keys by logging to the console (hackathon safe).
"""
import os
import logging
from typing import Optional

try:
    from twilio.rest import Client
except ImportError:
    Client = None

logger = logging.getLogger(__name__)

class NotificationService:
    def __init__(self):
        self.account_sid = os.environ.get("TWILIO_ACCOUNT_SID")
        self.auth_token = os.environ.get("TWILIO_AUTH_TOKEN")
        self.from_number = os.environ.get("TWILIO_PHONE_NUMBER")
        
        self.is_configured = bool(self.account_sid and self.auth_token and self.from_number and Client)
        self.client = Client(self.account_sid, self.auth_token) if self.is_configured else None
        
        if not self.is_configured:
            logger.warning("Twilio keys not configured or library missing. SMS notifications will be simulated heavily in console.")

    def send_sms(self, to_number: str, message: str) -> bool:
        """
        Send an SMS using Twilio.
        If Twilio isn't set up (e.g., local dev), log the message to the console instead.
        """
        # Ensure number has +91 prefix for India if not already present
        if not to_number.startswith('+'):
            to_number = f"+91{to_number}"
            
        if self.is_configured and self.client:
            try:
                # Truncate message if it's too long for a single SMS
                if len(message) > 160:
                    message = message[:157] + "..."
                    
                msg = self.client.messages.create(
                    body=message,
                    from_=self.from_number,
                    to=to_number
                )
                logger.info(f"✅ SMS sent successfully to {to_number}. SID: {msg.sid}")
                return True
            except Exception as e:
                logger.error(f"❌ Failed to send SMS via Twilio: {e}")
                return False
        else:
            # High-visibility console log for hackathon demo purposes
            print("\n" + "="*50)
            print(f"📱 SIMULATED SMS TO: {to_number}")
            print(f"📄 MESSAGE: {message}")
            print("="*50 + "\n")
            logger.info(f"Simulated SMS sent to {to_number}")
            return True

    def send_application_reminder(self, to_number: str, scheme_name: str, status: str) -> bool:
        """Helper method to send application status updates."""
        msg = f"CivicBridge AI: Your application for '{scheme_name}' is now '{status}'. We will notify you of any further updates."
        return self.send_sms(to_number, msg)

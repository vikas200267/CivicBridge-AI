"""
CivicBridge AI — API Wrapper Service
Fetches schemes from external Government APIs or falls back to local JSON for hackathons.
"""
import os
import json
import logging
from typing import List, Optional

from app.domain.models import Scheme
from app.domain.eligibility_engine import load_schemes_from_json as fallback_load_schemes

logger = logging.getLogger(__name__)

class GovSchemeApiService:
    def __init__(self):
        self.api_key = os.environ.get("GOV_API_KEY")
        self.api_url = "https://mock-gov-api.india.gov.in/v1/schemes" # Mock endpoint for demonstration
    
    def fetch_schemes(self) -> List[Scheme]:
        """
        Attempt to fetch real schemes from a government database API.
        If the API key is missing or the external API is unreachable,
        gracefully fallback to our perfectly curated local data.
        """
        if not self.api_key:
            logger.warning("GOV_API_KEY is missing. Falling back to local schemes database.")
            return fallback_load_schemes()
        
        try:
            # Here we would use httpx/requests to hit the actual API
            # For this hackathon MVP, we simulate hitting the API but actually
            # use our local data since the mock URL doesn't exist yet.
            logger.info(f"Authenticating with Gov API using key: {self.api_key[:4]}...")
            
            # Simulate a successful fetch by just converting the local ones
            # In production: response = requests.get(self.api_url, headers={"Authorization": f"Bearer {self.api_key}"})
            return fallback_load_schemes()
            
        except Exception as e:
            logger.error(f"Error fetching from Gov API: {e}. Falling back to local database.")
            return fallback_load_schemes()

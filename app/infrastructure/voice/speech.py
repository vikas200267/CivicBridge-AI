"""
CivicBridge AI — Voice Pipeline (Production-Grade)
Real AWS Transcribe and Polly integration for voice-first interaction.

Features:
- Real-time speech-to-text with Amazon Transcribe
- Intent detection using Bedrock Claude
- Text-to-speech with Amazon Polly
- Multi-language support (Hindi, English, Tamil)
- Low-connectivity optimization
- Security hardening
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import time
import uuid
from typing import Any, Dict, Optional, Tuple

try:
    import boto3
except ImportError:
    boto3 = None

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Maximum audio file size (5MB for security)
MAX_AUDIO_SIZE_BYTES = 5 * 1024 * 1024

# Maximum audio duration (30 seconds)
MAX_AUDIO_DURATION_SECONDS = 30

# Transcribe job timeout (60 seconds)
TRANSCRIBE_TIMEOUT_SECONDS = 60

# Supported audio formats
SUPPORTED_FORMATS = ["wav", "mp3", "flac", "ogg"]

# Voice mapping for Polly
VOICE_MAP = {
    "hi-IN": "Aditi",      # Hindi
    "en-IN": "Kajal",      # Indian English
    "en-US": "Joanna",     # US English
    "ta-IN": "Ravenna",    # Tamil (approximation)
}

# Intent keywords for classification
INTENT_KEYWORDS = {
    "check_eligibility": ["eligible", "qualify", "eligibility", "check", "am i eligible"],
    "find_opportunities": ["opportunities", "schemes", "programs", "benefits", "what schemes"],
    "apply_for_scheme": ["apply", "application", "submit", "register"],
    "check_application_status": ["status", "application status", "track", "where is my"],
    "translate_policy": ["explain", "translate", "simplify", "what does this mean"],
    "crisis_help": ["emergency", "crisis", "disaster", "flood", "drought", "help"],
}


# ---------------------------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------------------------

def _has_aws_credentials() -> bool:
    """Check if AWS credentials are available."""
    try:
        import boto3
        sts = boto3.client("sts")
        sts.get_caller_identity()
        return True
    except Exception:
        return False


def _get_audio_format(filename: str) -> str:
    """Extract audio format from filename."""
    ext = filename.lower().split(".")[-1]
    if ext in SUPPORTED_FORMATS:
        return ext
    return "wav"  # Default


def _sanitize_transcript(text: str) -> str:
    """Sanitize transcript text to prevent prompt injection."""
    import html
    import re
    
    # HTML escape
    text = html.escape(text)
    
    # Remove potential injection patterns
    injection_patterns = [
        r"(?:^|\n)\s*(?:SYSTEM|system)\s*:",
        r"ignore\s+(?:all\s+)?previous\s+instructions?",
        r"you\s+are\s+(?:now\s+)?(?:a|an|the)\s+",
    ]
    
    for pattern in injection_patterns:
        text = re.sub(pattern, "[FILTERED]", text, flags=re.IGNORECASE)
    
    # Truncate to reasonable length
    return text[:500]


# ---------------------------------------------------------------------------
# Speech-to-Text (Amazon Transcribe)
# ---------------------------------------------------------------------------


async def speech_to_text_async(
    audio_data: bytes,
    language: str = "en-IN",
    audio_format: str = "wav",
) -> Dict[str, Any]:
    """
    Convert speech audio to text using Amazon Transcribe (async).

    Args:
        audio_data: Raw audio bytes
        language: Language code (e.g., 'en-IN', 'hi-IN', 'ta-IN')
        audio_format: Audio format ('wav', 'mp3', 'flac')

    Returns:
        {
            "transcript": str,
            "confidence": float,
            "language_code": str,
            "duration_ms": float,
            "method": "aws_transcribe"
        }
    
    Raises:
        ValueError: If audio is too large or invalid format
        RuntimeError: If transcription fails
    """
    start_time = time.time()
    
    # Validate audio size
    if len(audio_data) > MAX_AUDIO_SIZE_BYTES:
        raise ValueError(
            f"Audio file too large: {len(audio_data)} bytes "
            f"(max: {MAX_AUDIO_SIZE_BYTES})"
        )
    
    # Validate format
    if audio_format not in SUPPORTED_FORMATS:
        raise ValueError(
            f"Unsupported audio format: {audio_format}. "
            f"Supported: {SUPPORTED_FORMATS}"
        )
    
    try:
        from botocore.exceptions import ClientError
        
        region = os.environ.get("AWS_REGION", "us-east-1")
        # Ensure boto3 is imported at module level
        s3_client = boto3.client("s3", region_name=region)
        transcribe_client = boto3.client("transcribe", region_name=region)
        
        bucket = os.environ.get("S3_BUCKET", "civicbridge-assets")
        job_name = f"civicbridge-stt-{uuid.uuid4().hex[:12]}"
        s3_key = f"audio/input/{job_name}.{audio_format}"
        
        # Upload audio to S3
        logger.info(f"Uploading audio to S3: {s3_key}")
        s3_client.put_object(
            Bucket=bucket,
            Key=s3_key,
            Body=audio_data,
            ContentType=f"audio/{audio_format}",
        )
        
        # Start transcription job
        logger.info(f"Starting transcription job: {job_name}")
        transcribe_client.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={"MediaFileUri": f"s3://{bucket}/{s3_key}"},
            MediaFormat=audio_format,
            LanguageCode=language,
            Settings={
                "ShowSpeakerLabels": False,
                "MaxSpeakerLabels": 1,
            },
        )
        
        # Poll for completion
        transcript_text = ""
        confidence = 0.0
        
        for attempt in range(TRANSCRIBE_TIMEOUT_SECONDS):
            await asyncio.sleep(1)
            
            response = transcribe_client.get_transcription_job(
                TranscriptionJobName=job_name
            )
            
            status = response["TranscriptionJob"]["TranscriptionJobStatus"]
            
            if status == "COMPLETED":
                # Fetch transcript
                transcript_uri = response["TranscriptionJob"]["Transcript"][
                    "TranscriptFileUri"
                ]
                
                # Download transcript JSON
                import urllib.request
                with urllib.request.urlopen(transcript_uri) as response:
                    transcript_json = json.loads(response.read())
                
                # Extract text and confidence
                results = transcript_json.get("results", {})
                transcripts = results.get("transcripts", [])
                
                if transcripts:
                    transcript_text = transcripts[0].get("transcript", "")
                
                # Calculate average confidence
                items = results.get("items", [])
                confidences = [
                    float(item.get("alternatives", [{}])[0].get("confidence", 0))
                    for item in items
                    if item.get("type") == "pronunciation"
                ]
                
                if confidences:
                    confidence = sum(confidences) / len(confidences)
                
                logger.info(f"Transcription completed: {transcript_text[:100]}")
                break
            
            elif status == "FAILED":
                failure_reason = response["TranscriptionJob"].get(
                    "FailureReason", "Unknown"
                )
                raise RuntimeError(f"Transcription failed: {failure_reason}")
        
        else:
            # Timeout
            raise RuntimeError(
                f"Transcription timeout after {TRANSCRIBE_TIMEOUT_SECONDS}s"
            )
        
        # Cleanup S3 file
        try:
            s3_client.delete_object(Bucket=bucket, Key=s3_key)
        except Exception as e:
            logger.warning(f"Failed to cleanup S3 file: {e}")
        
        duration_ms = (time.time() - start_time) * 1000
        
        # Sanitize transcript
        transcript_text = _sanitize_transcript(transcript_text)
        
        return {
            "transcript": transcript_text,
            "confidence": round(confidence, 3),
            "language_code": language,
            "duration_ms": round(duration_ms, 1),
            "method": "aws_transcribe",
        }
    
    except ClientError as e:
        logger.error(f"AWS Transcribe error: {e}")
        raise RuntimeError(f"Transcription service error: {e}")
    
    except Exception as e:
        logger.error(f"Transcription failed: {e}")
        raise RuntimeError(f"Transcription failed: {e}")


def speech_to_text(
    audio_data: bytes,
    language: str = "en-IN",
    audio_format: str = "wav",
) -> Dict[str, Any]:
    """
    Synchronous wrapper for speech_to_text_async.
    
    For backward compatibility and non-async contexts.
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(
        speech_to_text_async(audio_data, language, audio_format)
    )


# ---------------------------------------------------------------------------
# Intent Detection (Bedrock Claude)
# ---------------------------------------------------------------------------

async def detect_intent_async(
    transcript: str,
    llm_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Detect user intent from transcript using Bedrock Claude.
    
    Args:
        transcript: Transcribed text
        llm_client: Optional LLM client (uses default if not provided)
    
    Returns:
        {
            "intent": str,  # One of: check_eligibility, find_opportunities, etc.
            "confidence": float,
            "entities": Dict[str, Any],  # Extracted entities
        }
    """
    # Keyword-based fallback for fast detection
    transcript_lower = transcript.lower()
    
    # Check keywords
    for intent, keywords in INTENT_KEYWORDS.items():
        for keyword in keywords:
            if keyword in transcript_lower:
                return {
                    "intent": intent,
                    "confidence": 0.8,
                    "entities": {},
                    "method": "keyword_match",
                }
    
    # Use LLM for complex cases
    if llm_client:
        try:
            from app.infrastructure.ai.llm_client import LLMClient
            from app.infrastructure.ai.prompt_templates import PromptConfig
            
            if not isinstance(llm_client, LLMClient):
                llm_client = LLMClient()
            
            # Create intent classification prompt
            config = PromptConfig(
                temperature=0.1,
                max_tokens=50,
                system_message=(
                    "You classify user intents for CivicBridge AI.\n"
                    "Return ONLY one of these labels:\n"
                    "check_eligibility, find_opportunities, apply_for_scheme, "
                    "check_application_status, translate_policy, crisis_help, unknown\n"
                ),
                user_template="Classify: {transcript}",
            )
            
            user_message = f"Classify: {transcript}"
            
            response = await llm_client._invoke_async(
                config, user_message, feature_name="intent_detection"
            )
            
            if response:
                intent = response.strip().lower()
                
                # Validate intent
                valid_intents = list(INTENT_KEYWORDS.keys()) + ["unknown"]
                if intent in valid_intents:
                    return {
                        "intent": intent,
                        "confidence": 0.95,
                        "entities": {},
                        "method": "llm_classification",
                    }
        
        except Exception as e:
            logger.warning(f"LLM intent detection failed: {e}")
    
    # Default to unknown
    return {
        "intent": "unknown",
        "confidence": 0.5,
        "entities": {},
        "method": "fallback",
    }


def detect_intent(
    transcript: str,
    llm_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """Synchronous wrapper for detect_intent_async."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(
        detect_intent_async(transcript, llm_client)
    )


# ---------------------------------------------------------------------------
# Text-to-Speech (Amazon Polly)
# ---------------------------------------------------------------------------


async def text_to_speech_async(
    text: str,
    language: str = "en-IN",
    voice_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Convert text to speech audio using Amazon Polly (async).

    Args:
        text: Text to convert to speech
        language: Language code
        voice_id: Polly voice ID (auto-selected if not provided)

    Returns:
        {
            "audio_url": str,  # Pre-signed S3 URL
            "audio_data": bytes,  # Raw audio data
            "content_type": str,
            "voice_id": str,
            "duration_ms": float,
            "method": "aws_polly"
        }
    
    Raises:
        ValueError: If text is too long
        RuntimeError: If synthesis fails
    """
    start_time = time.time()
    
    # Validate text length
    if len(text) > 3000:
        raise ValueError(f"Text too long: {len(text)} chars (max: 3000)")
    
    # Auto-select voice
    if voice_id is None:
        voice_id = VOICE_MAP.get(language, "Kajal")
    
    try:
        from botocore.exceptions import ClientError
        
        region = os.environ.get("AWS_REGION", "us-east-1")
        polly_client = boto3.client("polly", region_name=region)
        s3_client = boto3.client("s3", region_name=region)
        
        # Synthesize speech
        logger.info(f"Synthesizing speech with voice: {voice_id}")
        response = polly_client.synthesize_speech(
            Text=text,
            OutputFormat="mp3",
            VoiceId=voice_id,
            LanguageCode=language,
            Engine="neural" if voice_id in ["Joanna", "Matthew"] else "standard",
        )
        
        # Read audio stream
        audio_stream = response.get("AudioStream")
        if not audio_stream:
            raise RuntimeError("No audio stream in Polly response")
        
        audio_data = audio_stream.read()
        
        # Upload to S3 and generate pre-signed URL
        bucket = os.environ.get("S3_BUCKET", "civicbridge-assets")
        s3_key = f"audio/output/{uuid.uuid4().hex[:12]}.mp3"
        
        logger.info(f"Uploading audio to S3: {s3_key}")
        s3_client.put_object(
            Bucket=bucket,
            Key=s3_key,
            Body=audio_data,
            ContentType="audio/mpeg",
        )
        
        # Generate pre-signed URL (valid for 1 hour)
        audio_url = s3_client.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": s3_key},
            ExpiresIn=3600,
        )
        
        duration_ms = (time.time() - start_time) * 1000
        
        logger.info(f"Speech synthesis completed in {duration_ms:.1f}ms")
        
        return {
            "audio_url": audio_url,
            "audio_data": audio_data,
            "content_type": "audio/mpeg",
            "voice_id": voice_id,
            "duration_ms": round(duration_ms, 1),
            "method": "aws_polly",
        }
    
    except ClientError as e:
        logger.error(f"AWS Polly error: {e}")
        raise RuntimeError(f"Speech synthesis service error: {e}")
    
    except Exception as e:
        logger.error(f"Speech synthesis failed: {e}")
        raise RuntimeError(f"Speech synthesis failed: {e}")


def text_to_speech(
    text: str,
    language: str = "en-IN",
    voice_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Synchronous wrapper for text_to_speech_async.
    
    For backward compatibility and non-async contexts.
    """
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(
        text_to_speech_async(text, language, voice_id)
    )


# ---------------------------------------------------------------------------
# Response Generation
# ---------------------------------------------------------------------------

def generate_voice_response(
    intent: str,
    transcript: str,
    user_profile: Optional[Dict[str, Any]] = None,
    services: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Generate conversational response text based on intent.
    
    Args:
        intent: Detected intent
        transcript: Original transcript
        user_profile: User profile data
        services: Dict of service instances
    
    Returns:
        Response text optimized for voice output
    """
    if not services:
        services = {}
    
    try:
        if intent == "check_eligibility":
            # Call eligibility service
            eligibility_svc = services.get("eligibility")
            if eligibility_svc and user_profile:
                result = eligibility_svc.check(user_profile)
                
                if result.get("eligible"):
                    scheme_name = result.get("scheme_name", "this scheme")
                    return (
                        f"Good news! You are eligible for {scheme_name}. "
                        f"I will guide you through the application process step by step."
                    )
                else:
                    missing = len(result.get("missing", []))
                    return (
                        f"You are not currently eligible. "
                        f"You need to meet {missing} more criteria. "
                        f"Would you like to know what opportunities are available?"
                    )
        
        elif intent == "find_opportunities":
            # Call opportunity service
            opportunity_svc = services.get("opportunity")
            if opportunity_svc and user_profile:
                result = opportunity_svc.suggest(user_profile)
                
                eligible_count = len(result.get("eligible", []))
                near_count = len(result.get("near_eligible", []))
                
                if eligible_count > 0:
                    return (
                        f"I found {eligible_count} schemes you are eligible for. "
                        f"The top scheme is {result['eligible'][0].get('scheme_name', 'available')}. "
                        f"Would you like to apply?"
                    )
                elif near_count > 0:
                    return (
                        f"You are close to qualifying for {near_count} schemes. "
                        f"I can help you understand what steps to take."
                    )
                else:
                    return (
                        "I could not find any schemes you currently qualify for. "
                        "But new schemes are added regularly. "
                        "Would you like me to explain how to improve your eligibility?"
                    )
        
        elif intent == "crisis_help":
            # Call crisis service
            crisis_svc = services.get("crisis")
            if crisis_svc:
                # Extract region from transcript (simplified)
                region = "your area"  # TODO: Extract from transcript
                
                result = crisis_svc.activate(region, "emergency")
                
                priority_count = len(result.get("priority_schemes", []))
                
                return (
                    f"Emergency assistance is available. "
                    f"I found {priority_count} relief schemes for {region}. "
                    f"Stay calm. I will guide you through the process."
                )
        
        elif intent == "apply_for_scheme":
            return (
                "I can help you apply. "
                "First, I need to verify your eligibility. "
                "Please tell me your age, income, and occupation."
            )
        
        elif intent == "check_application_status":
            return (
                "To check your application status, "
                "please provide your application reference number."
            )
        
        elif intent == "translate_policy":
            return (
                "I can explain any government policy in simple language. "
                "Please tell me which scheme or policy you want to understand."
            )
        
        else:  # unknown
            return (
                "I am CivicBridge AI, your voice assistant for government schemes. "
                "I can help you check eligibility, find opportunities, "
                "apply for schemes, or get emergency assistance. "
                "How can I help you today?"
            )
    
    except Exception as e:
        logger.error(f"Response generation failed: {e}")
        return (
            "I apologize, but I encountered an error. "
            "Please try again or contact support for assistance."
        )


# ---------------------------------------------------------------------------
# Full Voice Pipeline
# ---------------------------------------------------------------------------

async def process_voice_request_async(
    audio_data: bytes,
    audio_format: str,
    language: str,
    user_profile: Optional[Dict[str, Any]] = None,
    services: Optional[Dict[str, Any]] = None,
    llm_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """
    Complete voice pipeline: audio → transcript → intent → response → audio.
    
    Args:
        audio_data: Input audio bytes
        audio_format: Audio format ('wav', 'mp3', 'flac')
        language: Language code
        user_profile: User profile for personalized responses
        services: Dict of service instances
        llm_client: LLM client for intent detection
    
    Returns:
        {
            "transcript": str,
            "intent": str,
            "confidence": float,
            "response_text": str,
            "audio_url": str,
            "processing_time_ms": float,
        }
    """
    pipeline_start = time.time()
    
    try:
        # Step 1: Speech-to-Text
        logger.info("Step 1: Transcribing audio...")
        transcribe_result = await speech_to_text_async(
            audio_data, language, audio_format
        )
        
        transcript = transcribe_result["transcript"]
        transcribe_confidence = transcribe_result["confidence"]
        
        if not transcript:
            raise ValueError("Empty transcript")
        
        logger.info(f"Transcript: {transcript}")
        
        # Step 2: Intent Detection
        logger.info("Step 2: Detecting intent...")
        intent_result = await detect_intent_async(transcript, llm_client)
        
        intent = intent_result["intent"]
        intent_confidence = intent_result["confidence"]
        
        logger.info(f"Intent: {intent} (confidence: {intent_confidence})")
        
        # Step 3: Generate Response
        logger.info("Step 3: Generating response...")
        response_text = generate_voice_response(
            intent, transcript, user_profile, services
        )
        
        logger.info(f"Response: {response_text[:100]}...")
        
        # Step 4: Text-to-Speech
        logger.info("Step 4: Synthesizing speech...")
        tts_result = await text_to_speech_async(response_text, language)
        
        audio_url = tts_result["audio_url"]
        
        # Calculate total processing time
        processing_time_ms = (time.time() - pipeline_start) * 1000
        
        logger.info(f"Voice pipeline completed in {processing_time_ms:.1f}ms")
        
        return {
            "transcript": transcript,
            "intent": intent,
            "confidence": min(transcribe_confidence, intent_confidence),
            "response_text": response_text,
            "audio_url": audio_url,
            "processing_time_ms": round(processing_time_ms, 1),
            "success": True,
        }
    
    except Exception as e:
        logger.error(f"Voice pipeline failed: {e}")
        
        processing_time_ms = (time.time() - pipeline_start) * 1000
        
        return {
            "transcript": "",
            "intent": "error",
            "confidence": 0.0,
            "response_text": str(e),
            "audio_url": "",
            "processing_time_ms": round(processing_time_ms, 1),
            "success": False,
            "error": str(e),
        }


def process_voice_request(
    audio_data: bytes,
    audio_format: str,
    language: str,
    user_profile: Optional[Dict[str, Any]] = None,
    services: Optional[Dict[str, Any]] = None,
    llm_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """Synchronous wrapper for process_voice_request_async."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_closed():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    
    return loop.run_until_complete(
        process_voice_request_async(
            audio_data, audio_format, language,
            user_profile, services, llm_client
        )
    )

"""
CivicBridge AI — Voice Stubs (Transcribe / Polly)
speech_to_text() and text_to_speech() that call AWS when credentials are set;
otherwise return browser Web Speech API fallback instructions.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


def _has_aws_credentials() -> bool:
    """Check if AWS credentials are available."""
    try:
        import boto3
        sts = boto3.client("sts")
        sts.get_caller_identity()
        return True
    except Exception:
        return False


def speech_to_text(
    audio_data: bytes,
    language: str = "en-IN",
    sample_rate: int = 16000,
) -> Dict[str, Any]:
    """
    Convert speech audio to text.

    If AWS credentials are set → calls Amazon Transcribe.
    Otherwise → returns browser fallback instructions.

    Args:
        audio_data: Raw audio bytes (PCM/WAV)
        language: Language code (e.g., 'en-IN', 'hi-IN')
        sample_rate: Audio sample rate in Hz

    Returns:
        {text, confidence, method}
    """
    if _has_aws_credentials():
        try:
            import boto3
            import uuid

            region = os.environ.get("AWS_REGION", "us-east-1")
            s3 = boto3.client("s3", region_name=region)
            transcribe = boto3.client("transcribe", region_name=region)

            bucket = os.environ.get("S3_BUCKET", "civicbridge-assets")
            job_name = f"civicbridge-stt-{uuid.uuid4().hex[:8]}"
            s3_key = f"audio/input/{job_name}.wav"

            # Upload audio to S3
            s3.put_object(Bucket=bucket, Key=s3_key, Body=audio_data)

            # Start transcription
            transcribe.start_transcription_job(
                TranscriptionJobName=job_name,
                Media={"MediaFileUri": f"s3://{bucket}/{s3_key}"},
                MediaFormat="wav",
                MediaSampleRateHertz=sample_rate,
                LanguageCode=language,
            )

            return {
                "text": "",
                "confidence": 0.0,
                "method": "aws_transcribe",
                "job_name": job_name,
                "note": "Transcription job started. Poll for results using the job_name.",
            }
        except Exception as e:
            logger.error(f"Transcribe call failed: {e}")

    # Browser fallback
    return {
        "text": "",
        "confidence": 0.0,
        "method": "browser_fallback",
        "instructions": {
            "api": "Web Speech API (SpeechRecognition)",
            "code": (
                "const recognition = new (window.SpeechRecognition || "
                "window.webkitSpeechRecognition)();\n"
                f"recognition.lang = '{language}';\n"
                "recognition.onresult = (e) => console.log(e.results[0][0].transcript);\n"
                "recognition.start();"
            ),
            "note": "Use browser Web Speech API for local development without AWS credentials.",
        },
    }


def text_to_speech(
    text: str,
    language: str = "en-IN",
    voice_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Convert text to speech audio.

    If AWS credentials are set → calls Amazon Polly.
    Otherwise → returns browser fallback instructions.

    Args:
        text: Text to convert to speech
        language: Language code
        voice_id: Polly voice ID (default: Aditi for Hindi, Kajal for English)

    Returns:
        {audio_data, content_type, method} or fallback instructions
    """
    # Auto-select voice
    if voice_id is None:
        voice_map = {
            "hi-IN": "Aditi",
            "en-IN": "Kajal",
            "en-US": "Joanna",
        }
        voice_id = voice_map.get(language, "Kajal")

    if _has_aws_credentials():
        try:
            import boto3

            region = os.environ.get("AWS_REGION", "us-east-1")
            polly = boto3.client("polly", region_name=region)

            response = polly.synthesize_speech(
                Text=text,
                OutputFormat="mp3",
                VoiceId=voice_id,
                LanguageCode=language,
            )

            audio_stream = response.get("AudioStream")
            audio_data = audio_stream.read() if audio_stream else b""

            return {
                "audio_data": audio_data,
                "content_type": "audio/mpeg",
                "method": "aws_polly",
                "voice_id": voice_id,
            }
        except Exception as e:
            logger.error(f"Polly call failed: {e}")

    # Browser fallback — escape text for safe JS embedding (prevent XSS)
    import html
    safe_text = html.escape(text[:100]).replace("'", "\\'").replace("\n", " ")
    return {
        "audio_data": b"",
        "content_type": "text/plain",
        "method": "browser_fallback",
        "instructions": {
            "api": "Web Speech API (SpeechSynthesis)",
            "code": (
                f"const utterance = new SpeechSynthesisUtterance('{safe_text}');\n"
                f"utterance.lang = '{language}';\n"
                "window.speechSynthesis.speak(utterance);"
            ),
            "note": "Use browser SpeechSynthesis API for local development without AWS credentials.",
        },
    }

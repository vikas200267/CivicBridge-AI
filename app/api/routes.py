"""
CivicBridge AI — API Routes
FastAPI HTTP endpoints matching the contract from design.md.
Includes voice-first interaction pipeline.
"""
from __future__ import annotations

import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, File, UploadFile, Form
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

from app.auth.rbac import require_role

from app.domain.models import (
    AppealRequest,
    ApplyRequest,
    CheckEligibilityRequest,
    CrisisActivation,
    SuggestOpportunitiesRequest,
    TranslationRequest,
)
from app.infrastructure.ai.secure_llm_client import SecureLLMClient
from app.infrastructure.ai.retriever import Retriever
from app.infrastructure.db.sqlite_repository import SQLiteRepository
from app.infrastructure.events.event_bus import get_event_bus
from app.infrastructure.identity.consent_logger import ConsentLogger
from app.infrastructure.sync.sync_manager import SyncManager
from app.infrastructure.voice.speech import process_voice_request_async
from app.services.admin_service import AdminService
from app.services.application_service import ApplicationService
from app.services.crisis_service import CrisisService
from app.services.eligibility_service import EligibilityService
from app.services.opportunity_service import OpportunityService
from app.services.translation_service import TranslationService
from app.services.notification_service import NotificationService

router = APIRouter()

# --- Dependency wiring (simple for MVP, no DI framework) ---
_repo = SQLiteRepository()
_event_bus = get_event_bus()
_retriever = Retriever(repository=_repo, use_local_fallback=True)  # Use local for MVP
_llm = SecureLLMClient(retriever=_retriever)
_llm.set_retriever(_retriever)
_consent = ConsentLogger(_repo)
_eligibility_svc = EligibilityService(_llm)
_opportunity_svc = OpportunityService(repository=_repo, event_bus=_event_bus, llm_client=_llm)
_application_svc = ApplicationService(_repo, _llm)
_translation_svc = TranslationService(_llm)
_crisis_svc = CrisisService(llm_client=_llm, repository=_repo)
_admin_svc = AdminService(retriever=_retriever, repository=_repo)
_sync_manager = SyncManager(_repo, event_bus=_event_bus)
_notifier = NotificationService()


# ---------------------------------------------------------------------------
# POST /check-eligibility
# ---------------------------------------------------------------------------
@router.post("/check-eligibility")
async def check_eligibility(req: CheckEligibilityRequest):
    """
    Check if a user profile meets scheme eligibility criteria.
    
    Optimized with caching for <150ms response time.
    """
    result = await _eligibility_svc.check_async(req.user_profile, req.scheme_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# ---------------------------------------------------------------------------
# POST /suggest-opportunities
# ---------------------------------------------------------------------------
@router.post("/suggest-opportunities")
async def suggest_opportunities(req: SuggestOpportunitiesRequest):
    """
    Find eligible and near-eligible opportunities for a user.
    
    Optimized with caching for <250ms response time.
    """
    user_id = getattr(req, "user_id", None)
    return await _opportunity_svc.suggest_async(req.user_profile, user_id=user_id)


# ---------------------------------------------------------------------------
# GET /opportunities/cached
# ---------------------------------------------------------------------------
@router.get("/opportunities/cached/{user_id}")
def get_cached_opportunities(user_id: str):
    """
    Get cached opportunity results for a user.
    
    Returns last recomputed results without triggering recomputation.
    This ensures separation of compute layer and read layer.
    """
    cached = _opportunity_svc.get_cached_opportunities(user_id)
    if cached is None:
        raise HTTPException(
            status_code=404,
            detail="No cached opportunities found for this user"
        )
    return cached


# ---------------------------------------------------------------------------
# POST /apply
# ---------------------------------------------------------------------------
@router.post("/apply")
def apply(req: ApplyRequest):
    """Create a new application and trigger SMS notification. Requires consent."""
    if not req.consent:
        raise HTTPException(status_code=400, detail="Consent required before applying")

    # Log consent
    _consent.log_consent(req.user_id, "application_create", granted=True)

    result = _application_svc.create(
        user_id=req.user_id,
        scheme_id=req.scheme_id,
        form_data=req.form_data,
    )
    
    # Send SMS notification - defaults to form_data phone number or a dummy if none provided
    phone = req.form_data.get("phone", "+919876543210")
    _notifier.send_application_reminder(
        to_number=phone,
        scheme_name=req.scheme_id,
        status="Submitted"
    )
    
    return result


# ---------------------------------------------------------------------------
# GET /status/{application_id}
# ---------------------------------------------------------------------------
@router.get("/status/{application_id}")
def status(application_id: str):
    """Get application status and timeline."""
    app = _application_svc.get_status(application_id)
    if app is None:
        raise HTTPException(status_code=404, detail="Application not found")
    return app


# ---------------------------------------------------------------------------
# POST /activate-crisis
# ---------------------------------------------------------------------------
@router.post("/activate-crisis")
def activate_crisis(req: CrisisActivation):
    """Activate crisis mode for a region."""
    return _crisis_svc.activate(req.region, req.crisis_type)


# ---------------------------------------------------------------------------
# POST /translate
# ---------------------------------------------------------------------------
@router.post("/translate")
def translate(req: TranslationRequest):
    """Simplify policy text using AI with RAG context grounding."""
    return _translation_svc.simplify(
        req.policy_text, req.target_language, scheme_id=req.scheme_id
    )


# ---------------------------------------------------------------------------
# POST /appeal
# ---------------------------------------------------------------------------
@router.post("/appeal")
def appeal(req: AppealRequest):
    """Generate an AI-assisted appeal draft with RAG context grounding."""
    return _application_svc.generate_appeal(
        application_id=req.application_id,
        rejection_reason=req.rejection_reason,
        user_context=req.user_context,
        scheme_id=req.scheme_id,
    )


# ---------------------------------------------------------------------------
# POST /admin/reindex-schemes (Admin Only)
# ---------------------------------------------------------------------------
@router.post("/admin/reindex-schemes", dependencies=[Depends(require_role("admin"))])
def reindex_schemes():
    """
    Reindex all schemes for RAG retrieval.
    
    This endpoint:
    - Generates embeddings for all scheme documents
    - Stores chunks in the repository
    - Enables semantic search for AI responses
    
    Note: In production, this should be protected with admin RBAC.
    """
    result = _admin_svc.reindex_schemes()
    
    if not result["success"]:
        raise HTTPException(
            status_code=500,
            detail=f"Reindexing failed: {result.get('error', 'Unknown error')}"
        )
    
    return result


# ---------------------------------------------------------------------------
# POST /admin/reindex-scheme/{scheme_id} (Admin Only)
# ---------------------------------------------------------------------------
@router.post("/admin/reindex-scheme/{scheme_id}", dependencies=[Depends(require_role("admin"))])
def reindex_single_scheme(scheme_id: str):
    """
    Reindex a single scheme for RAG retrieval.
    
    Useful when a scheme is updated or added.
    
    Note: In production, this should be protected with admin RBAC.
    """
    result = _admin_svc.reindex_single_scheme(scheme_id)
    
    if not result["success"]:
        raise HTTPException(
            status_code=404 if "not found" in result.get("error", "") else 500,
            detail=result.get("error", "Unknown error")
        )
    
    return result


# ---------------------------------------------------------------------------
# GET /sync/status
# ---------------------------------------------------------------------------
@router.get("/sync/status")
def sync_status():
    """
    Get current sync queue status.
    
    Returns:
        {
            "pending_count": int,
            "failed_count": int,
            "oldest_pending": Optional[str],
            "last_sync_time": Optional[str]
        }
    """
    return _sync_manager.get_sync_status()


# ---------------------------------------------------------------------------
# POST /sync/process
# ---------------------------------------------------------------------------
@router.post("/sync/process")
def process_sync(background_tasks: BackgroundTasks):
    """
    Manually trigger sync queue processing.
    
    Processes all pending operations in the background and returns summary.
    
    Returns:
        {
            "processed": int,
            "succeeded": int,
            "failed": int,
            "conflicts": int,
            "results": List[SyncResult]
        }
    """
    return _sync_manager.process_sync_queue()


# ---------------------------------------------------------------------------
# POST /voice/process (Voice Pipeline)
# ---------------------------------------------------------------------------
@router.post("/voice/process")
async def process_voice(
    audio_file: UploadFile = File(...),
    language: str = Form("en-IN"),
    user_id: str = Form(None),
):
    """
    Process voice input through complete pipeline.
    
    Flow:
    1. Upload audio file
    2. Transcribe speech (Amazon Transcribe)
    3. Detect intent (Bedrock Claude)
    4. Call appropriate service
    5. Generate response text
    6. Synthesize speech (Amazon Polly)
    7. Return audio URL
    
    Args:
        audio_file: Audio file (wav, mp3, flac) - max 5MB
        language: Language code (en-IN, hi-IN, ta-IN)
        user_id: Optional user ID for personalized responses
    
    Returns:
        {
            "transcript": str,
            "intent": str,
            "confidence": float,
            "response_text": str,
            "audio_url": str,
            "processing_time_ms": float
        }
    """
    try:
        # Validate file size (5MB limit)
        MAX_SIZE = 5 * 1024 * 1024
        audio_data = await audio_file.read()
        
        if len(audio_data) > MAX_SIZE:
            raise HTTPException(
                status_code=413,
                detail=f"Audio file too large: {len(audio_data)} bytes (max: {MAX_SIZE})"
            )
        
        # Extract audio format from filename
        audio_format = audio_file.filename.split(".")[-1].lower()
        if audio_format not in ["wav", "mp3", "flac", "ogg"]:
            audio_format = "wav"  # Default
        
        # Get user profile if user_id provided
        user_profile = None
        if user_id:
            # TODO: Fetch user profile from repository
            user_profile = {"user_id": user_id}
        
        # Prepare services dict
        services = {
            "eligibility": _eligibility_svc,
            "opportunity": _opportunity_svc,
            "crisis": _crisis_svc,
            "application": _application_svc,
            "translation": _translation_svc,
        }
        
        # Process voice request
        result = await process_voice_request_async(
            audio_data=audio_data,
            audio_format=audio_format,
            language=language,
            user_profile=user_profile,
            services=services,
            llm_client=_llm,
        )
        
        if not result.get("success"):
            raise HTTPException(
                status_code=500,
                detail=result.get("error", "Voice processing failed")
            )
        
        return result
    
    except HTTPException:
        raise
    
    except Exception as e:
        logger.error(f"Voice endpoint error: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Voice processing failed: {str(e)}"
        )

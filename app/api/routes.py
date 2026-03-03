"""
CivicBridge AI — API Routes
FastAPI HTTP endpoints matching the contract from design.md.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.domain.models import (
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
from app.services.admin_service import AdminService
from app.services.application_service import ApplicationService
from app.services.crisis_service import CrisisService
from app.services.eligibility_service import EligibilityService
from app.services.opportunity_service import OpportunityService
from app.services.translation_service import TranslationService

router = APIRouter()

# --- Dependency wiring (simple for MVP, no DI framework) ---
_repo = SQLiteRepository()
_event_bus = get_event_bus()
_retriever = Retriever(repository=_repo, use_local_fallback=True)  # Use local for MVP
_llm = SecureLLMClient(retriever=_retriever)
_llm.set_retriever(_retriever)
_consent = ConsentLogger(_repo)
_eligibility_svc = EligibilityService(_llm)
_opportunity_svc = OpportunityService(repository=_repo, event_bus=_event_bus)
_application_svc = ApplicationService(_repo, _llm)
_translation_svc = TranslationService(_llm)
_crisis_svc = CrisisService()
_admin_svc = AdminService(retriever=_retriever, repository=_repo)
_sync_manager = SyncManager(_repo)


# ---------------------------------------------------------------------------
# POST /check-eligibility
# ---------------------------------------------------------------------------
@router.post("/check-eligibility")
def check_eligibility(req: CheckEligibilityRequest):
    """Check if a user profile meets scheme eligibility criteria."""
    result = _eligibility_svc.check(req.user_profile, req.scheme_id)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result


# ---------------------------------------------------------------------------
# POST /suggest-opportunities
# ---------------------------------------------------------------------------
@router.post("/suggest-opportunities")
def suggest_opportunities(req: SuggestOpportunitiesRequest):
    """Find eligible and near-eligible opportunities for a user."""
    return _opportunity_svc.suggest(req.user_profile)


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
    """Create a new application. Requires consent."""
    if not req.consent:
        raise HTTPException(status_code=400, detail="Consent required before applying")

    # Log consent
    _consent.log_consent(req.user_id, "application_create", granted=True)

    return _application_svc.create(
        user_id=req.user_id,
        scheme_id=req.scheme_id,
        form_data=req.form_data,
    )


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
    """Simplify policy text using AI."""
    return _translation_svc.simplify(req.policy_text, req.target_language)


# ---------------------------------------------------------------------------
# POST /admin/reindex-schemes (Admin Only)
# ---------------------------------------------------------------------------
@router.post("/admin/reindex-schemes")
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
@router.post("/admin/reindex-scheme/{scheme_id}")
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
            "oldest_pending": Optional[str]
        }
    """
    return _sync_manager.get_sync_status()


# ---------------------------------------------------------------------------
# POST /sync/process
# ---------------------------------------------------------------------------
@router.post("/sync/process")
def process_sync():
    """
    Manually trigger sync queue processing.
    
    Processes all pending operations and returns summary.
    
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

"""
CivicBridge AI — Domain Models (Security Hardened)
Pydantic data models with strict validation rules.
"""
from __future__ import annotations

import secrets
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator, constr, confloat, conint


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class SchemeCategory(str, Enum):
    SCHOLARSHIP = "scholarship"
    SKILL = "skill"
    WELFARE = "welfare"
    EMERGENCY = "emergency"


class CriterionOperator(str, Enum):
    EQ = "eq"
    GT = "gt"
    LT = "lt"
    IN = "in"


class ApplicationStatus(str, Enum):
    DRAFT = "draft"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    APPEALED = "appealed"


# ---------------------------------------------------------------------------
# User Profile
# ---------------------------------------------------------------------------

class Address(BaseModel):
    state: Optional[constr(max_length=100)] = None
    district: Optional[constr(max_length=100)] = None
    pincode: Optional[constr(max_length=10, pattern=r'^[0-9]{5,6}$')] = None


class PersonalInfo(BaseModel):
    name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    address: Optional[Address] = None


class Preferences(BaseModel):
    language: str = "en"
    communication_channel: str = "app"
    notification_frequency: str = "immediate"


class EligibilityProfile(BaseModel):
    income: Optional[float] = None
    category: Optional[str] = None
    education: Optional[str] = None
    employment: Optional[str] = None
    family_size: Optional[int] = None


class UserProfile(BaseModel):
    """Flat profile used for eligibility checks — fields map to scheme criteria."""
    income: Optional[confloat(ge=0, le=100_000_000)] = None
    age: Optional[conint(ge=0, le=150)] = None
    gender: Optional[constr(max_length=20)] = None
    state: Optional[constr(max_length=100)] = None
    district: Optional[constr(max_length=100)] = None
    category: Optional[constr(max_length=50)] = None
    education: Optional[constr(max_length=50)] = None
    employment: Optional[constr(max_length=50)] = None
    family_size: Optional[conint(ge=0, le=50)] = None


# ---------------------------------------------------------------------------
# Scheme
# ---------------------------------------------------------------------------

class EligibilityCriterion(BaseModel):
    field: str
    operator: CriterionOperator
    value: Any
    required: bool = True


class SchemeDocument(BaseModel):
    type: str
    required: bool = True
    alternatives: List[str] = Field(default_factory=list)


class ApplicationProcess(BaseModel):
    portal: Optional[str] = None
    deadline: Optional[str] = None
    steps: List[str] = Field(default_factory=list)


class Scheme(BaseModel):
    schemeId: str
    name: str
    description: str = ""
    category: SchemeCategory
    eligibilityCriteria: List[EligibilityCriterion] = Field(default_factory=list)
    documents: List[SchemeDocument] = Field(default_factory=list)
    applicationProcess: Optional[ApplicationProcess] = None


# ---------------------------------------------------------------------------
# Eligibility Result
# ---------------------------------------------------------------------------

class EligibilityExplanation(BaseModel):
    summary: str = ""
    missing_criteria: List[str] = Field(default_factory=list)
    actionable_steps: List[str] = Field(default_factory=list)


class EligibilityResult(BaseModel):
    eligible: bool
    scheme_id: str
    scheme_name: str
    matched: List[str] = Field(default_factory=list)
    missing: List[str] = Field(default_factory=list)
    explanation: Optional[EligibilityExplanation] = None


# ---------------------------------------------------------------------------
# Opportunity
# ---------------------------------------------------------------------------

class OpportunityEntry(BaseModel):
    scheme_id: str
    scheme_name: str
    gap_score: float
    missing: List[str] = Field(default_factory=list)


class OpportunityResult(BaseModel):
    eligible: List[OpportunityEntry] = Field(default_factory=list)
    near_eligible: List[OpportunityEntry] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Gap Detection (AI-enriched)
# ---------------------------------------------------------------------------

class GapDetectionEntry(BaseModel):
    scheme_id: str
    scheme_name: str = ""
    missing_skill: str = ""
    realistic_path: str = ""
    estimated_timeline: str = ""


class GapDetectionResult(BaseModel):
    gap_analysis: List[GapDetectionEntry] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Crisis Guidance (AI-generated)
# ---------------------------------------------------------------------------

class CrisisGuidance(BaseModel):
    calm_explanation: str = ""
    relief_guidance: str = ""
    steps: List[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

class TimelineEntry(BaseModel):
    status: str
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    notes: str = ""


class Application(BaseModel):
    application_id: str = Field(default_factory=lambda: secrets.token_urlsafe(24))
    user_id: constr(min_length=1, max_length=100)
    scheme_id: constr(min_length=1, max_length=50)
    status: ApplicationStatus = ApplicationStatus.DRAFT
    form_data: Dict[str, Any] = Field(default_factory=dict)
    documents: List[Dict[str, Any]] = Field(default_factory=list, max_length=20)
    timeline: List[TimelineEntry] = Field(default_factory=list, max_length=100)
    government_ref_id: Optional[constr(max_length=100)] = None
    created_at: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


# ---------------------------------------------------------------------------
# Appeal
# ---------------------------------------------------------------------------

class AppealRequest(BaseModel):
    application_id: constr(min_length=1, max_length=100)
    rejection_reason: constr(min_length=1, max_length=2000)
    user_context: constr(max_length=2000) = ""
    scheme_id: Optional[constr(max_length=50)] = None


class AppealResult(BaseModel):
    appeal_draft: str
    grounds: List[str] = Field(default_factory=list)
    recommended_action: str = ""


# ---------------------------------------------------------------------------
# Consent
# ---------------------------------------------------------------------------

class ConsentRecord(BaseModel):
    user_id: str
    purpose: str
    granted: bool
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())


# ---------------------------------------------------------------------------
# Crisis
# ---------------------------------------------------------------------------

class CrisisActivation(BaseModel):
    region: constr(min_length=1, max_length=100)
    crisis_type: constr(min_length=1, max_length=50)


class CrisisResult(BaseModel):
    crisis_active: bool
    region: str = ""
    crisis_type: str = ""
    priority_schemes: List[Dict[str, Any]] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Translation
# ---------------------------------------------------------------------------

class TranslationRequest(BaseModel):
    policy_text: constr(min_length=1, max_length=10000)
    target_language: constr(max_length=10, pattern=r'^[a-z]{2}(-[A-Z]{2})?$') = "en"
    scheme_id: Optional[constr(max_length=50)] = None


class TranslationResult(BaseModel):
    simplified_text: str
    key_points: List[str] = Field(default_factory=list)
    reading_level: str = "grade_5"


# ---------------------------------------------------------------------------
# API Request/Response models
# ---------------------------------------------------------------------------

class CheckEligibilityRequest(BaseModel):
    user_profile: Dict[str, Any]
    scheme_id: Optional[constr(max_length=50)] = None

    @field_validator('user_profile')
    @classmethod
    def validate_profile_size(cls, v):
        if len(v) > 30:
            raise ValueError('user_profile must have at most 30 fields')
        return v


class SuggestOpportunitiesRequest(BaseModel):
    user_profile: Dict[str, Any]

    @field_validator('user_profile')
    @classmethod
    def validate_profile_size(cls, v):
        if len(v) > 30:
            raise ValueError('user_profile must have at most 30 fields')
        return v


class ApplyRequest(BaseModel):
    user_id: constr(min_length=1, max_length=100)
    scheme_id: constr(min_length=1, max_length=50)
    form_data: Dict[str, Any] = Field(default_factory=dict)
    consent: bool = False

    @field_validator('form_data')
    @classmethod
    def validate_form_data_size(cls, v):
        if len(v) > 50:
            raise ValueError('form_data must have at most 50 fields')
        return v

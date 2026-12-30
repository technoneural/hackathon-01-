from typing import Any, Literal, Optional
from pydantic import BaseModel, Field, field_validator


SupportedLanguage = Literal["hi", "en"]


class HealthResponse(BaseModel):
    status: str
    gemini_configured: bool
    gemini_connected: bool
    active_model: Optional[str] = None
    mode: Literal["live", "degraded", "unconfigured"]
    message: str


class LanguageAssistantRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=2000)
    language: SupportedLanguage = "hi"
    context_type: Literal[
        "platform_help",
        "job_explanation",
        "registration_help",
        "application_help",
    ] = "platform_help"
    job_id: Optional[int] = None


class LanguageAssistantResponse(BaseModel):
    answer: str
    simple_hindi_summary: str
    suggested_next_steps: list[str] = Field(default_factory=list)
    language: SupportedLanguage
    model_used: str
    is_live_ai: bool = True


class SmartMatchRequest(BaseModel):
    customer_query: str = Field(..., min_length=3, max_length=2000)
    city: Optional[str] = None
    only_available: bool = True
    limit: int = Field(default=5, ge=1, le=20)


class ExtractedMatchCriteria(BaseModel):
    required_skill: str
    job_category: str
    secondary_skills: list[str] = Field(default_factory=list)
    detected_city: Optional[str] = None
    urgency: Literal["low", "normal", "urgent"] = "normal"
    reasoning_hi: str
    reasoning_en: str


class MatchedWorker(BaseModel):
    id: int
    name: str
    primary_skill: str
    skills: list[str]
    category: str
    city: str
    area: str
    experience_years: int
    rating: float
    is_available: bool
    phone_type: Literal["smartphone", "keypad"]
    preferred_language: str
    hunar_headline: str


class SmartMatchResponse(BaseModel):
    criteria: ExtractedMatchCriteria
    matched_workers: list[MatchedWorker]
    total_found: int
    selection_source: Literal["database_filter"] = "database_filter"
    model_used: str
    is_live_ai: bool = True


class JobDescriptionRequest(BaseModel):
    raw_input: str = Field(..., min_length=4, max_length=3000)
    language: SupportedLanguage = "hi"
    city: Optional[str] = None
    locality: Optional[str] = None
    save_to_db: bool = False


class LocationFields(BaseModel):
    city: Optional[str] = None
    locality: Optional[str] = None
    landmark: Optional[str] = None
    pincode: Optional[str] = None


class StructuredJobPosting(BaseModel):
    job_title: str = Field(..., min_length=2, max_length=200)
    category: str = Field(..., min_length=2, max_length=100)
    required_skills: list[str] = Field(..., min_length=1)
    work_description: str = Field(..., min_length=5)
    work_description_hi: str = Field(..., min_length=5)
    location_fields: LocationFields
    estimated_work_complexity: Literal["low", "medium", "high"]
    complexity_reason: str
    ivr_summary_hi: str

    @field_validator("required_skills")
    @classmethod
    def validate_skills_non_empty(cls, v: list[str]) -> list[str]:
        cleaned = [s.strip() for s in v if s and s.strip()]
        if not cleaned:
            raise ValueError("required_skills must include at least one skill")
        return cleaned


class JobDescriptionResponse(BaseModel):
    job: StructuredJobPosting
    saved_job_id: Optional[int] = None
    model_used: str
    is_live_ai: bool = True


class WorkerProfileRequest(BaseModel):
    raw_description: str = Field(..., min_length=4, max_length=2000)
    worker_name: str = Field(..., min_length=2, max_length=100)
    city: str = Field(default="Indore", min_length=2, max_length=100)
    area: str = Field(default="Vijay Nagar", min_length=2, max_length=100)
    preferred_language: SupportedLanguage = "hi"
    phone_type: Literal["smartphone", "keypad"] = "smartphone"
    save_to_db: bool = False


class HunarCardProfile(BaseModel):
    hunar_headline: str = Field(..., min_length=3, max_length=160)
    primary_skill: str = Field(..., min_length=2, max_length=80)
    skills: list[str] = Field(..., min_length=1)
    category: str = Field(..., min_length=2, max_length=80)
    experience_years: int = Field(default=0, ge=0, le=60)
    bio_hi: str = Field(..., min_length=5)
    bio_en: str = Field(..., min_length=5)
    service_highlights: list[str] = Field(default_factory=list)


class WorkerProfileResponse(BaseModel):
    hunar_card: HunarCardProfile
    saved_worker_id: Optional[int] = None
    model_used: str
    is_live_ai: bool = True


class CostEstimationRequest(BaseModel):
    work_description: str = Field(..., min_length=3, max_length=2000)
    city: str = Field(default="Indore", min_length=2, max_length=100)
    language: SupportedLanguage = "hi"


class CostEstimationResponse(BaseModel):
    status: Literal["available", "approximate", "unavailable"]
    matched_service_type: Optional[str] = None
    currency: str = "INR"
    min_cost_inr: Optional[int] = None
    max_cost_inr: Optional[int] = None
    unit: Optional[str] = None
    data_source: str
    explanation: str
    disclaimer: str
    model_used: str
    is_live_ai: bool = True


class KaamKiChaiRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=2000)
    topic: Literal[
        "finding_work",
        "skill_development",
        "customer_communication",
        "profile_improvement",
        "job_descriptions",
        "general",
    ] = "general"
    language: SupportedLanguage = "hi"


class KaamKiChaiResponse(BaseModel):
    reply: str
    actionable_tips: list[str] = Field(default_factory=list)
    language: SupportedLanguage
    topic: str
    model_used: str
    is_live_ai: bool = True


class BasicPhoneJobBriefRequest(BaseModel):
    job_id: Optional[int] = None
    raw_requirement: Optional[str] = None
    worker_skill_notes: Optional[str] = None


class BasicPhoneJobBriefResponse(BaseModel):
    simplified_job_text_hi: str
    ivr_voice_script_hi: str
    dtmf_menu: dict[str, str]
    structured_job_summary: dict[str, Any]
    organized_worker_skills: list[str] = Field(default_factory=list)
    telephony_note: str
    model_used: str
    is_live_ai: bool = True

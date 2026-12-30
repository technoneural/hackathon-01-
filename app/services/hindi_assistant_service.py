from typing import Any
from pydantic import BaseModel, Field

from app.core.languages import get_language_spec
from app.db.database import get_job_by_id
from app.models.schemas import (
    BasicPhoneJobBriefRequest,
    BasicPhoneJobBriefResponse,
    KaamKiChaiRequest,
    KaamKiChaiResponse,
    LanguageAssistantRequest,
    LanguageAssistantResponse,
)
from app.services.gemini_service import GeminiService, geminiService


class _AssistantStructuredReply(BaseModel):
    answer: str = Field(..., min_length=5)
    simple_hindi_summary: str = Field(..., min_length=5)
    suggested_next_steps: list[str] = Field(default_factory=list)


class _KaamKiChaiStructuredReply(BaseModel):
    reply: str = Field(..., min_length=5)
    actionable_tips: list[str] = Field(default_factory=list)


class _BasicPhoneStructuredOutput(BaseModel):
    simplified_job_text_hi: str = Field(..., min_length=5)
    ivr_voice_script_hi: str = Field(..., min_length=5)
    dtmf_option_1: str = Field(..., min_length=3)
    dtmf_option_2: str = Field(..., min_length=3)
    dtmf_option_9: str = Field(..., min_length=3)
    category: str = Field(..., min_length=2)
    required_skills: list[str] = Field(default_factory=list)
    city_or_area: str = Field(default="Not specified")
    organized_worker_skills: list[str] = Field(default_factory=list)


VOICE_ASSISTANT_SYSTEM = """You are the KaamNexa Voice & Language Assistant helping blue-collar workers in India.
Explain KaamNexa usage, registration, job details, and job applications clearly and respectfully.
Always provide:
1. 'answer' in the user's requested language.
2. 'simple_hindi_summary' in very simple, everyday Hindi so any worker can understand easily.
3. 'suggested_next_steps' as 2-4 short actionable bullets.
Do not invent fake jobs, payouts, or guarantees."""

KAAM_KI_CHAI_SYSTEM = """You are 'Kaam Ki Chai', KaamNexa's friendly AI mentor for skilled workers and customers.
Give practical, encouraging, real-world guidance on:
- finding work
- skill development
- customer communication
- profile (Hunar Card) improvement
- writing clear job descriptions
Keep answers grounded, respectful, and easy to act on."""

BASIC_PHONE_SYSTEM = """You are KaamNexa's behind-the-scenes Basic Keypad Phone Accessibility engine.
CRITICAL CONTEXT:
- Keypad-phone workers MUST NOT be forced to use an AI chatbot.
- You run silently in the backend to simplify requirements and prepare short Hindi IVR voice scripts for an external IVR/telephony system (e.g., Exotel/Twilio).
- Keep 'ivr_voice_script_hi' under 40 words in clear spoken Hindi so it sounds natural on a phone call.
- Provide clear DTMF press options (1, 2, 9) and organize any worker skill notes into clean tags."""


class HindiAssistantService:
    def __init__(self, ai_service: GeminiService = geminiService) -> None:
        self._ai = ai_service

    def assist_worker(self, req: LanguageAssistantRequest) -> LanguageAssistantResponse:
        lang_spec = get_language_spec(req.language)
        job_context = ""
        if req.job_id is not None:
            job = get_job_by_id(req.job_id)
            if job:
                job_context = (
                    f"\nReferenced Database Job #{job['id']}:\n"
                    f"- Title: {job['job_title']}\n"
                    f"- Category: {job['category']}\n"
                    f"- Skills: {', '.join(job['required_skills'])}\n"
                    f"- Location: {job.get('locality') or ''}, {job.get('city') or ''}\n"
                    f"- Description: {job['work_description']}\n"
                )
            else:
                job_context = f"\nNote: Job ID {req.job_id} was not found in the database.\n"

        prompt = (
            f"Context type: {req.context_type}\n"
            f"Requested language: {lang_spec.name_en} ({lang_spec.code}). {lang_spec.instruction}\n"
            f"User query: {req.query}\n"
            f"{job_context}"
        )
        structured, model_used = self._ai.generate_structured(
            prompt=prompt,
            response_schema=_AssistantStructuredReply,
            system_instruction=VOICE_ASSISTANT_SYSTEM,
            temperature=0.3,
        )
        return LanguageAssistantResponse(
            answer=structured.answer,
            simple_hindi_summary=structured.simple_hindi_summary,
            suggested_next_steps=structured.suggested_next_steps,
            language=req.language,
            model_used=model_used,
            is_live_ai=True,
        )

    def kaam_ki_chai(self, req: KaamKiChaiRequest) -> KaamKiChaiResponse:
        lang_spec = get_language_spec(req.language)
        prompt = (
            f"Topic: {req.topic}\n"
            f"Requested language: {lang_spec.name_en} ({lang_spec.code}). {lang_spec.instruction}\n"
            f"User question: {req.question}"
        )
        structured, model_used = self._ai.generate_structured(
            prompt=prompt,
            response_schema=_KaamKiChaiStructuredReply,
            system_instruction=KAAM_KI_CHAI_SYSTEM,
            temperature=0.4,
        )
        return KaamKiChaiResponse(
            reply=structured.reply,
            actionable_tips=structured.actionable_tips,
            language=req.language,
            topic=req.topic,
            model_used=model_used,
            is_live_ai=True,
        )

    def generate_basic_phone_brief(
        self, req: BasicPhoneJobBriefRequest
    ) -> BasicPhoneJobBriefResponse:
        job_text = req.raw_requirement or ""
        if req.job_id is not None:
            job = get_job_by_id(req.job_id)
            if job:
                job_text = (
                    f"Title: {job['job_title']}. Category: {job['category']}. "
                    f"Location: {job.get('locality') or ''}, {job.get('city') or ''}. "
                    f"Details: {job['work_description']}"
                )
        if not job_text.strip():
            job_text = "General local skilled work inquiry from customer."

        prompt = (
            f"Job requirement to simplify for keypad phone IVR: {job_text}\n"
            f"Worker skill notes to organize (if any): {req.worker_skill_notes or 'None'}\n"
            "Generate simplified Hindi job text, spoken Hindi IVR script, DTMF menu labels, "
            "structured job summary fields, and organized worker skills."
        )
        structured, model_used = self._ai.generate_structured(
            prompt=prompt,
            response_schema=_BasicPhoneStructuredOutput,
            system_instruction=BASIC_PHONE_SYSTEM,
            temperature=0.2,
        )
        summary: dict[str, Any] = {
            "category": structured.category,
            "required_skills": structured.required_skills,
            "city_or_area": structured.city_or_area,
        }
        return BasicPhoneJobBriefResponse(
            simplified_job_text_hi=structured.simplified_job_text_hi,
            ivr_voice_script_hi=structured.ivr_voice_script_hi,
            dtmf_menu={
                "1": structured.dtmf_option_1,
                "2": structured.dtmf_option_2,
                "9": structured.dtmf_option_9,
            },
            structured_job_summary=summary,
            organized_worker_skills=structured.organized_worker_skills,
            telephony_note=(
                "IVR script only: actual outbound/inbound phone calls and DTMF capture "
                "must be executed by an external IVR/telephony gateway (not Gemini)."
            ),
            model_used=model_used,
            is_live_ai=True,
        )


hindiAssistantService = HindiAssistantService()

from app.core.languages import get_language_spec
from app.db.database import insert_job
from app.models.schemas import (
    JobDescriptionRequest,
    JobDescriptionResponse,
    StructuredJobPosting,
)
from app.services.gemini_service import GeminiService, geminiService


JOB_DESC_SYSTEM_INSTRUCTION = """You are the AI Job Description Generator for KaamNexa.
Convert simple customer notes (Hindi, Hinglish, or English) into a clean, structured job posting JSON.
CRITICAL RULES:
- Never invent specific phone numbers, fake worker names, or exact price quotes not given by the user.
- Extract location_fields (city, locality, landmark, pincode) only if provided or clearly implied; otherwise leave null.
- Classify estimated_work_complexity as 'low', 'medium', or 'high' with a practical complexity_reason.
- Always produce:
  1. work_description in the requested language
  2. work_description_hi in simple, clear Hindi
  3. ivr_summary_hi: a short 1-2 sentence spoken-style Hindi summary suitable for a basic keypad-phone IVR system.
"""


class JobDescriptionService:
    def __init__(self, ai_service: GeminiService = geminiService) -> None:
        self._ai = ai_service

    def generate_job_posting(self, req: JobDescriptionRequest) -> JobDescriptionResponse:
        lang_spec = get_language_spec(req.language)
        prompt = (
            f"Raw customer requirement: {req.raw_input}\n"
            f"Requested primary language: {lang_spec.name_en} ({lang_spec.code}). {lang_spec.instruction}\n"
            f"Provided city: {req.city or 'Not provided'}\n"
            f"Provided locality: {req.locality or 'Not provided'}\n"
            "Generate the structured job posting."
        )
        structured, model_used = self._ai.generate_structured(
            prompt=prompt,
            response_schema=StructuredJobPosting,
            system_instruction=JOB_DESC_SYSTEM_INSTRUCTION,
            temperature=0.2,
        )

        # Ensure explicit city/locality overrides null extraction if supplied by caller
        if req.city and not structured.location_fields.city:
            structured.location_fields.city = req.city
        if req.locality and not structured.location_fields.locality:
            structured.location_fields.locality = req.locality

        saved_id = None
        if req.save_to_db:
            saved_id = insert_job(
                {
                    "job_title": structured.job_title,
                    "category": structured.category,
                    "required_skills": structured.required_skills,
                    "work_description": structured.work_description,
                    "work_description_hi": structured.work_description_hi,
                    "city": structured.location_fields.city,
                    "locality": structured.location_fields.locality,
                    "estimated_complexity": structured.estimated_work_complexity,
                    "ivr_summary_hi": structured.ivr_summary_hi,
                }
            )

        return JobDescriptionResponse(
            job=structured,
            saved_job_id=saved_id,
            model_used=model_used,
            is_live_ai=True,
        )


jobDescriptionService = JobDescriptionService()

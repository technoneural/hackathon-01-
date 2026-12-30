from app.core.languages import get_language_spec
from app.db.database import insert_worker
from app.models.schemas import (
    HunarCardProfile,
    WorkerProfileRequest,
    WorkerProfileResponse,
)
from app.services.gemini_service import GeminiService, geminiService


WORKER_PROFILE_SYSTEM_INSTRUCTION = """You are the AI Worker Profile Assistant (Hunar Card Builder) for KaamNexa.
Help skilled workers turn brief spoken or written notes into a respectful, clear, professional Hunar Card.
CRITICAL RULES:
- Stay faithful to the worker's stated skills and years of experience; never fabricate degrees, certifications, or experience years not stated.
- Keep language warm, dignified, and easy for customers and workers to read.
- Provide both bio_hi (simple Hindi) and bio_en (clear English), plus concise service_highlights.
"""


class WorkerProfileService:
    def __init__(self, ai_service: GeminiService = geminiService) -> None:
        self._ai = ai_service

    def build_hunar_card(self, req: WorkerProfileRequest) -> WorkerProfileResponse:
        lang_spec = get_language_spec(req.preferred_language)
        prompt = (
            f"Worker Name: {req.worker_name}\n"
            f"City/Area: {req.city}, {req.area}\n"
            f"Preferred Language: {lang_spec.name_en} ({lang_spec.code})\n"
            f"Worker's own description: {req.raw_description}\n"
            "Create a structured Hunar Card JSON."
        )
        card, model_used = self._ai.generate_structured(
            prompt=prompt,
            response_schema=HunarCardProfile,
            system_instruction=WORKER_PROFILE_SYSTEM_INSTRUCTION,
            temperature=0.25,
        )

        saved_id = None
        if req.save_to_db:
            saved_id = insert_worker(
                {
                    "name": req.worker_name,
                    "primary_skill": card.primary_skill,
                    "skills": card.skills,
                    "category": card.category,
                    "city": req.city,
                    "area": req.area,
                    "experience_years": card.experience_years,
                    "rating": 4.5,
                    "is_available": True,
                    "phone_type": req.phone_type,
                    "preferred_language": req.preferred_language,
                    "hunar_headline": card.hunar_headline,
                }
            )

        return WorkerProfileResponse(
            hunar_card=card,
            saved_worker_id=saved_id,
            model_used=model_used,
            is_live_ai=True,
        )


workerProfileService = WorkerProfileService()

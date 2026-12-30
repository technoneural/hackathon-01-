from app.db.database import filter_workers
from app.models.schemas import (
    ExtractedMatchCriteria,
    MatchedWorker,
    SmartMatchRequest,
    SmartMatchResponse,
)
from app.services.gemini_service import GeminiService, geminiService


MATCH_SYSTEM_INSTRUCTION = """You are the Smart Job Matching interpreter for KaamNexa, an Indian blue-collar and skilled worker platform.
Your job is ONLY to interpret the customer's requirement (often in Hindi, Hinglish, or English) and extract structured search criteria.
CRITICAL RULES:
- Do NOT invent worker names, phone numbers, availability, or prices.
- Map skills to standard canonical trade names when clear (e.g., Electrician, Plumber, Painter, Carpenter, AC Technician, Mason).
- Map categories to standard categories (e.g., Electrical Repair, Plumbing, Painting, Carpentry, Appliance Repair, Masonry).
- Provide concise reasoning in both Hindi (reasoning_hi) and English (reasoning_en).
"""


class JobMatchingService:
    def __init__(self, ai_service: GeminiService = geminiService) -> None:
        self._ai = ai_service

    def match_workers(self, req: SmartMatchRequest) -> SmartMatchResponse:
        prompt = (
            f"Customer requirement: {req.customer_query}\n"
            f"Explicit city filter (if any): {req.city or 'Not specified'}\n"
            "Extract the required skill, job category, secondary skills, any city mentioned in the text, and urgency."
        )
        criteria, model_used = self._ai.generate_structured(
            prompt=prompt,
            response_schema=ExtractedMatchCriteria,
            system_instruction=MATCH_SYSTEM_INSTRUCTION,
            temperature=0.1,
        )

        effective_city = req.city or criteria.detected_city
        rows = filter_workers(
            required_skill=criteria.required_skill,
            job_category=criteria.job_category,
            secondary_skills=criteria.secondary_skills,
            city=effective_city,
            only_available=req.only_available,
            limit=req.limit,
        )
        # If city filter returned 0 and city was only inferred (not explicitly requested), retry across all cities
        if not rows and not req.city and criteria.detected_city:
            rows = filter_workers(
                required_skill=criteria.required_skill,
                job_category=criteria.job_category,
                secondary_skills=criteria.secondary_skills,
                city=None,
                only_available=req.only_available,
                limit=req.limit,
            )

        matched = [MatchedWorker(**r) for r in rows]
        return SmartMatchResponse(
            criteria=criteria,
            matched_workers=matched,
            total_found=len(matched),
            selection_source="database_filter",
            model_used=model_used,
            is_live_ai=True,
        )


jobMatchingService = JobMatchingService()

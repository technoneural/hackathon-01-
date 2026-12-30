import json
from pathlib import Path
from typing import Literal, Optional
from pydantic import BaseModel, Field

from app.core.languages import get_language_spec
from app.models.schemas import CostEstimationRequest, CostEstimationResponse
from app.services.gemini_service import GeminiService, geminiService


PRICING_FILE = Path(__file__).resolve().parent.parent / "data" / "local_pricing.json"


class _CostMatchClassification(BaseModel):
    matched_service_key: Optional[str] = None
    explanation: str = Field(..., min_length=5)


def load_local_pricing() -> dict:
    with PRICING_FILE.open("r", encoding="utf-8") as f:
        return json.load(f)


class CostEstimationService:
    def __init__(self, ai_service: GeminiService = geminiService) -> None:
        self._ai = ai_service

    def estimate_cost(self, req: CostEstimationRequest) -> CostEstimationResponse:
        lang_spec = get_language_spec(req.language)
        pricing_data = load_local_pricing()
        rates = pricing_data["rates"]
        metadata = pricing_data["metadata"]

        catalog_summary = "\n".join(
            f"- service_key={r['service_key']} | category={r['category']} | keywords={', '.join(r['keywords'])} | range=INR {r['min_inr']}-{r['max_inr']} {r['unit']} | cities={', '.join(r['cities'])}"
            for r in rates
        )

        system_instruction = (
            "You are KaamNexa's Cost Estimation Assistant. "
            "CRITICAL RULE: NEVER invent market prices or numbers not present in the provided local rate catalog. "
            "Pick a matched_service_key ONLY if the user's work description clearly corresponds to one of the listed rate cards. "
            "If none match, set matched_service_key to null and clearly state in 'explanation' that verified local pricing data is unavailable for this task."
        )
        prompt = (
            f"Customer work description: {req.work_description}\n"
            f"City: {req.city}\n"
            f"Language: {lang_spec.name_en} ({lang_spec.code}). {lang_spec.instruction}\n"
            f"Available local rate catalog ({metadata['source']}):\n{catalog_summary}"
        )

        classified, model_used = self._ai.generate_structured(
            prompt=prompt,
            response_schema=_CostMatchClassification,
            system_instruction=system_instruction,
            temperature=0.1,
        )

        matched_rate = next(
            (r for r in rates if r["service_key"] == classified.matched_service_key),
            None,
        )

        if not matched_rate:
            return CostEstimationResponse(
                status="unavailable",
                matched_service_type=None,
                min_cost_inr=None,
                max_cost_inr=None,
                unit=None,
                data_source=metadata["source"],
                explanation=classified.explanation,
                disclaimer=(
                    "Local pricing data is unavailable for this specific service. "
                    "No market price was invented; please request an on-site quote from a verified worker."
                ),
                model_used=model_used,
                is_live_ai=True,
            )

        city_supported = any(c.lower() == req.city.strip().lower() for c in matched_rate["cities"])
        status: Literal["available", "approximate"] = "available" if city_supported else "approximate"
        disclaimer = (
            metadata["note"]
            if city_supported
            else f"Benchmark rate from {', '.join(matched_rate['cities'])}; exact pricing in {req.city} is approximate. {metadata['note']}"
        )

        return CostEstimationResponse(
            status=status,
            matched_service_type=matched_rate["service_key"],
            min_cost_inr=matched_rate["min_inr"],
            max_cost_inr=matched_rate["max_inr"],
            unit=matched_rate["unit"],
            data_source=metadata["source"],
            explanation=classified.explanation,
            disclaimer=disclaimer,
            model_used=model_used,
            is_live_ai=True,
        )


costEstimationService = CostEstimationService()

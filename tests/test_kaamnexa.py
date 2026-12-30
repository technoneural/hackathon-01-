from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from google.genai import errors

from app.core.config import get_gemini_api_key
from app.db.database import init_db
from app.main import app
from app.models.schemas import (
    BasicPhoneJobBriefRequest,
    CostEstimationRequest,
    JobDescriptionRequest,
    KaamKiChaiRequest,
    LanguageAssistantRequest,
    SmartMatchRequest,
    WorkerProfileRequest,
)
from app.services.cost_estimation_service import CostEstimationService
from app.services.gemini_service import (
    GeminiAuthError,
    GeminiModelUnavailableError,
    GeminiNotConfiguredError,
    GeminiRateLimitError,
    GeminiService,
    geminiService,
)
from app.services.hindi_assistant_service import HindiAssistantService
from app.services.job_description_service import JobDescriptionService
from app.services.job_matching_service import JobMatchingService
from app.services.worker_profile_service import WorkerProfileService

PROJECT_ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)


# ---------------------------------------------------------------------------
# Security & Configuration Tests
# ---------------------------------------------------------------------------


def test_env_local_in_gitignore() -> None:
    gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env.local" in gitignore


def test_frontend_never_exposes_api_key() -> None:
    html = (PROJECT_ROOT / "app" / "static" / "index.html").read_text(encoding="utf-8")
    assert "GEMINI_API_KEY" not in html
    assert "AQ.Ab8" not in html
    assert "AIza" not in html


def test_health_never_exposes_secret_key() -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.text
    key = get_gemini_api_key()
    if key:
        assert key not in body


def test_languages_endpoint_includes_hi_and_en() -> None:
    res = client.get("/api/languages")
    assert res.status_code == 200
    codes = {lang["code"]: lang["enabled"] for lang in res.json()["languages"]}
    assert codes["hi"] is True
    assert codes["en"] is True
    assert "mr" in codes and codes["mr"] is False  # Future regional architecture


# ---------------------------------------------------------------------------
# Error, Missing Key, Unavailable Model & Rate-Limit Handling Tests
# ---------------------------------------------------------------------------


def test_missing_api_key_raises_not_configured() -> None:
    svc = GeminiService(api_key="")
    with pytest.raises(GeminiNotConfiguredError) as exc_info:
        svc.generate_structured("hello", response_schema=MagicMock())
    assert exc_info.value.status_code == 503


def test_rate_limit_429_maps_cleanly(monkeypatch: pytest.MonkeyPatch) -> None:
    svc = GeminiService(api_key="dummy-test-key-not-real")
    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = errors.APIError(
        429, {"error": {"message": "Quota exceeded"}}
    )
    monkeypatch.setattr(svc, "_create_client", lambda: fake_client)

    from app.models.schemas import ExtractedMatchCriteria

    with pytest.raises(GeminiRateLimitError) as exc_info:
        svc.generate_structured("test", response_schema=ExtractedMatchCriteria)
    assert exc_info.value.status_code == 429


def test_auth_error_403_does_not_leak_key(monkeypatch: pytest.MonkeyPatch) -> None:
    secret = "super-secret-dummy-key-12345"
    svc = GeminiService(api_key=secret)
    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = errors.APIError(
        403, {"error": {"message": f"Invalid key {secret}"}}
    )
    monkeypatch.setattr(svc, "_create_client", lambda: fake_client)

    from app.models.schemas import ExtractedMatchCriteria

    with pytest.raises(GeminiAuthError) as exc_info:
        svc.generate_structured("test", response_schema=ExtractedMatchCriteria)
    assert secret not in str(exc_info.value)
    assert exc_info.value.status_code == 502


def test_unavailable_models_404_tries_all_and_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    svc = GeminiService(api_key="dummy-test-key")
    fake_client = MagicMock()
    fake_client.models.generate_content.side_effect = errors.APIError(
        404, {"error": {"message": "Model not found"}}
    )
    monkeypatch.setattr(svc, "_create_client", lambda: fake_client)

    from app.models.schemas import ExtractedMatchCriteria

    with pytest.raises(GeminiModelUnavailableError) as exc_info:
        svc.generate_structured("test", response_schema=ExtractedMatchCriteria)
    assert exc_info.value.status_code == 503
    assert fake_client.models.generate_content.call_count >= 2


def test_503_model_high_demand_falls_back_to_next_model(monkeypatch: pytest.MonkeyPatch) -> None:
    svc = GeminiService(api_key="dummy-test-key")
    fake_client = MagicMock()
    ok_resp = MagicMock()
    ok_resp.text = (
        '{"required_skill": "Electrician", "job_category": "Electrical Repair", '
        '"secondary_skills": [], "detected_city": null, "urgency": "normal", '
        '"reasoning_hi": "Bijli ka kaam hai.", "reasoning_en": "Electrical work."}'
    )
    fake_client.models.generate_content.side_effect = [
        errors.APIError(503, {"error": {"message": "High demand"}}),
        ok_resp,
    ]
    monkeypatch.setattr(svc, "_create_client", lambda: fake_client)

    from app.models.schemas import ExtractedMatchCriteria

    parsed, model_used = svc.generate_structured("test", response_schema=ExtractedMatchCriteria)
    assert parsed.required_skill == "Electrician"
    assert model_used == "gemini-3.5-flash"


# ---------------------------------------------------------------------------
# Database Filtering & Grounded Cost Logic Tests (No Fake AI Workers/Prices)
# ---------------------------------------------------------------------------


def test_smart_matching_uses_db_only_and_never_invents_workers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    init_db()
    fake_ai = MagicMock(spec=GeminiService)
    from app.models.schemas import ExtractedMatchCriteria

    fake_ai.generate_structured.return_value = (
        ExtractedMatchCriteria(
            required_skill="Electrician",
            job_category="Electrical Repair",
            secondary_skills=["Ceiling Fan Repair", "Switchboard Wiring"],
            detected_city="Indore",
            urgency="normal",
            reasoning_hi="Pankhe aur switch ke kaam ke liye Electrician chahiye.",
            reasoning_en="Fan and switch repair requires an Electrician.",
        ),
        "gemini-2.5-flash",
    )

    service = JobMatchingService(ai_service=fake_ai)
    resp = service.match_workers(
        SmartMatchRequest(customer_query="Mujhe ghar ka fan aur switch theek karwana hai.")
    )
    assert resp.selection_source == "database_filter"
    assert resp.total_found >= 1
    assert all("Electrician" in w.skills or w.primary_skill == "Electrician" for w in resp.matched_workers)
    assert all(w.is_available for w in resp.matched_workers)


def test_cost_estimation_marks_unavailable_when_no_rate_card(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_ai = MagicMock(spec=GeminiService)
    from app.services.cost_estimation_service import _CostMatchClassification

    fake_ai.generate_structured.return_value = (
        _CostMatchClassification(
            matched_service_key=None,
            explanation="Is kaam ke liye local rate card uplabdh nahi hai.",
        ),
        "gemini-2.5-flash",
    )
    service = CostEstimationService(ai_service=fake_ai)
    resp = service.estimate_cost(
        CostEstimationRequest(work_description="Swimming pool waterproofing", city="Indore", language="hi")
    )
    assert resp.status == "unavailable"
    assert resp.min_cost_inr is None
    assert resp.max_cost_inr is None


# ---------------------------------------------------------------------------
# Live Gemini Integration Tests (Run only when GEMINI_API_KEY is live)
# ---------------------------------------------------------------------------


@pytest.mark.live_gemini
def test_live_gemini_all_features() -> None:
    if not geminiService.is_configured():
        pytest.skip("GEMINI_API_KEY not configured")

    connected, model, message = geminiService.check_connection()
    if not connected:
        pytest.fail(f"Live Gemini connection failed: {message}")
    assert model is not None

    # 1. Hindi & English Language Assistant
    hi_resp = HindiAssistantService(geminiService).assist_worker(
        LanguageAssistantRequest(
            query="KaamNexa par registration kaise kare?",
            language="hi",
            context_type="registration_help",
        )
    )
    assert len(hi_resp.answer) > 10
    assert len(hi_resp.simple_hindi_summary) > 5

    en_resp = HindiAssistantService(geminiService).assist_worker(
        LanguageAssistantRequest(
            query="How do I apply for a job on KaamNexa?",
            language="en",
            context_type="application_help",
        )
    )
    assert len(en_resp.answer) > 10

    # 2. Job Description Generator
    job_resp = JobDescriptionService(geminiService).generate_job_posting(
        JobDescriptionRequest(
            raw_input="Indore Vijay Nagar me ghar ka pankha aur switch board theek karwana hai.",
            language="hi",
            save_to_db=False,
        )
    )
    assert job_resp.job.job_title
    assert job_resp.job.required_skills
    assert job_resp.job.estimated_work_complexity in ("low", "medium", "high")

    # 3. Worker Hunar Card Generator
    worker_resp = WorkerProfileService(geminiService).build_hunar_card(
        WorkerProfileRequest(
            worker_name="Mahesh Sen",
            raw_description="Main 5 saal se painting ka kaam karta hu.",
            preferred_language="hi",
            save_to_db=False,
        )
    )
    assert worker_resp.hunar_card.experience_years == 5
    assert worker_resp.hunar_card.bio_hi

    # 4. Smart Job Matching (AI extraction + DB filter)
    match_resp = JobMatchingService(geminiService).match_workers(
        SmartMatchRequest(
            customer_query="Mujhe ghar ka fan aur switch theek karwana hai.",
            city="Indore",
        )
    )
    assert "electric" in match_resp.criteria.required_skill.lower()
    assert match_resp.total_found >= 1

    # 5. Cost Estimation (Grounded)
    cost_resp = CostEstimationService(geminiService).estimate_cost(
        CostEstimationRequest(
            work_description="Ceiling fan aur switchboard repair",
            city="Indore",
            language="hi",
        )
    )
    assert cost_resp.status == "available"
    assert cost_resp.min_cost_inr is not None

    # 6. Kaam Ki Chai + Basic Phone IVR Brief
    chai_resp = HindiAssistantService(geminiService).kaam_ki_chai(
        KaamKiChaiRequest(
            question="Apna Hunar Card behtar kaise banaye?",
            topic="profile_improvement",
            language="hi",
        )
    )
    assert len(chai_resp.reply) > 10

    ivr_resp = HindiAssistantService(geminiService).generate_basic_phone_brief(
        BasicPhoneJobBriefRequest(
            raw_requirement="Palasia me nal tapak raha hai, plumber chahiye.",
            worker_skill_notes="nal fitting, pipe repair",
        )
    )
    assert len(ivr_resp.ivr_voice_script_hi) > 5
    assert "1" in ivr_resp.dtmf_menu

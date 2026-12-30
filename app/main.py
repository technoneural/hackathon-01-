from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.languages import list_languages
from app.db.database import init_db, list_jobs, list_workers
from app.models.schemas import (
    BasicPhoneJobBriefRequest,
    BasicPhoneJobBriefResponse,
    CostEstimationRequest,
    CostEstimationResponse,
    HealthResponse,
    JobDescriptionRequest,
    JobDescriptionResponse,
    KaamKiChaiRequest,
    KaamKiChaiResponse,
    LanguageAssistantRequest,
    LanguageAssistantResponse,
    SmartMatchRequest,
    SmartMatchResponse,
    WorkerProfileRequest,
    WorkerProfileResponse,
)
from app.services.cost_estimation_service import costEstimationService
from app.services.gemini_service import GeminiServiceError, geminiService
from app.services.hindi_assistant_service import hindiAssistantService
from app.services.job_description_service import jobDescriptionService
from app.services.job_matching_service import jobMatchingService
from app.services.worker_profile_service import workerProfileService

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="KaamNexa Gemini AI API",
    description="Secure backend API routes powered by Google Gemini API for KaamNexa.",
    version="1.0.0",
)

if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.on_event("startup")
def on_startup() -> None:
    init_db()


@app.exception_handler(GeminiServiceError)
async def gemini_error_handler(_request: Request, exc: GeminiServiceError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": str(exc),
            "is_live_ai": False,
            "mode": "error",
        },
    )


@app.exception_handler(ValueError)
async def value_error_handler(_request: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"error": str(exc)})


@app.get("/", include_in_schema=False)
def root() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health", response_model=HealthResponse)
def health(probe: bool = False) -> HealthResponse:
    configured = geminiService.is_configured()
    if not configured:
        return HealthResponse(
            status="degraded",
            gemini_configured=False,
            gemini_connected=False,
            active_model=None,
            mode="unconfigured",
            message="GEMINI_API_KEY is not configured. Live AI endpoints will return 503.",
        )

    if not probe:
        return HealthResponse(
            status="ok",
            gemini_configured=True,
            gemini_connected=False,
            active_model=geminiService._active_model,
            mode="live",
            message="GEMINI_API_KEY configured. Pass ?probe=true to run a live Gemini connectivity check.",
        )

    connected, model, message = geminiService.check_connection()
    return HealthResponse(
        status="ok" if connected else "degraded",
        gemini_configured=True,
        gemini_connected=connected,
        active_model=model,
        mode="live" if connected else "degraded",
        message=message,
    )


@app.get("/api/languages")
def get_languages() -> dict:
    return {"languages": list_languages()}


@app.get("/api/workers")
def get_workers() -> dict:
    return {"workers": list_workers()}


@app.get("/api/jobs")
def get_jobs() -> dict:
    return {"jobs": list_jobs()}


@app.post("/api/assistant/language", response_model=LanguageAssistantResponse)
def language_assistant(req: LanguageAssistantRequest) -> LanguageAssistantResponse:
    return hindiAssistantService.assist_worker(req)


@app.post("/api/jobs/match", response_model=SmartMatchResponse)
def smart_job_match(req: SmartMatchRequest) -> SmartMatchResponse:
    return jobMatchingService.match_workers(req)


@app.post("/api/jobs/generate", response_model=JobDescriptionResponse)
def generate_job_description(req: JobDescriptionRequest) -> JobDescriptionResponse:
    return jobDescriptionService.generate_job_posting(req)


@app.post("/api/workers/hunar-card", response_model=WorkerProfileResponse)
def generate_hunar_card(req: WorkerProfileRequest) -> WorkerProfileResponse:
    return workerProfileService.build_hunar_card(req)


@app.post("/api/cost/estimate", response_model=CostEstimationResponse)
def estimate_cost(req: CostEstimationRequest) -> CostEstimationResponse:
    return costEstimationService.estimate_cost(req)


@app.post("/api/assistant/kaam-ki-chai", response_model=KaamKiChaiResponse)
def kaam_ki_chai(req: KaamKiChaiRequest) -> KaamKiChaiResponse:
    return hindiAssistantService.kaam_ki_chai(req)


@app.post("/api/basic-phone/brief", response_model=BasicPhoneJobBriefResponse)
def basic_phone_brief(req: BasicPhoneJobBriefRequest) -> BasicPhoneJobBriefResponse:
    return hindiAssistantService.generate_basic_phone_brief(req)

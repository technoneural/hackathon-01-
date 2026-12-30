# KaamNexa — Google Gemini AI Integration (FastAPI)

Secure FastAPI backend and bilingual workbench powered by the official `google-genai` Python SDK.

## Architecture

`Frontend (app/static/index.html) -> Backend API (FastAPI) -> Google Gemini API (google-genai) -> Pydantic Schema Validation -> SQLite DB / UI`

Reusable backend services in `app/services/`:
- `geminiService` (`app/services/gemini_service.py`)
- `jobMatchingService` (`app/services/job_matching_service.py`)
- `jobDescriptionService` (`app/services/job_description_service.py`)
- `workerProfileService` (`app/services/worker_profile_service.py`)
- `hindiAssistantService` (`app/services/hindi_assistant_service.py`)
- `costEstimationService` (`app/services/cost_estimation_service.py`)

## Setup

1. Copy `.env.example` to `.env.local` and set `GEMINI_API_KEY`.
2. Never commit `.env.local` (listed in `.gitignore`) and never expose `GEMINI_API_KEY` in frontend code.
3. Install dependencies and run locally:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

4. Deploy to Vercel:
   - Add `GEMINI_API_KEY` in **Vercel Project Settings -> Environment Variables**.
   - `vercel.json` + `api/index.py` route requests to FastAPI.

## Testing

```bash
# Unit & security tests (no live API quota consumed)
pytest -m "not live_gemini"

# Full test suite including live Gemini API verification
pytest
```

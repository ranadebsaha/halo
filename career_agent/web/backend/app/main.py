"""Private FastAPI app for the RDS Career Atlas web frontend.

Authentication is real local Google OAuth (authorization-code + PKCE + nonce);
the deterministic mock sign-in seam exists only when
CAREER_AGENT_ENABLE_MOCK_AUTH=true and is never a fallback. In mock mode every
endpoint serves deterministic fixtures and never contacts a provider; in live mode
/api/chat and every structured workflow call the private model with typed output
parsing, schema validation, and source-grounding checks. Live mode requires
MODEL_BASE_URL and MODEL_NAME in the environment: missing configuration returns a
clear 502, and malformed or ungrounded model output returns a clear 502 — no route
ever returns mock content labelled as live.
"""

from __future__ import annotations

from pathlib import Path

from dotenv import load_dotenv

# Load the local backend .env (git-ignored) reliably for the documented command
# `python -m uvicorn app.main:app --port 8000` from career_agent/web/backend.
# Values are never printed, logged, or exposed — only read at runtime by name.
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .routers import activity, assistant, auth, calendar, career_map, chat, development, diagnostic, health, jobs, mail, onboarding, posts, profile, records, resume, roadmap
from .services.google_oauth import OAuthConfigError, OAuthProtocolError
from .services.inference import ProviderConfigError
from .services.resume_extraction import ResumeRejected

app = FastAPI(title="RDS Career Atlas — Private Backend", version="0.1.0")

# Narrow CORS for the documented local frontend origins only. Credentials are
# required because the mock session travels in an HttpOnly cookie, so the
# origin list must stay explicit (never "*") and the records API needs
# PUT/PATCH/DELETE alongside GET/POST.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.exception_handler(ProviderConfigError)
async def provider_config_error_handler(_: Request, exc: ProviderConfigError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(OAuthConfigError)
async def oauth_config_error_handler(_: Request, exc: OAuthConfigError) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": str(exc)})


@app.exception_handler(OAuthProtocolError)
async def oauth_protocol_error_handler(_: Request, exc: OAuthProtocolError) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(RuntimeError)
async def provider_error_handler(_: Request, exc: RuntimeError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(ResumeRejected)
async def resume_rejected_handler(_: Request, exc: ResumeRejected) -> JSONResponse:
    # Safe upload rejections: a stable code and a user-safe message — never a
    # parser trace, file content, or personal data.
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail, "code": exc.code})


for router in (auth.router, health.router, chat.router, resume.router, jobs.router, calendar.router, mail.router, posts.router, roadmap.router, records.router, onboarding.router, profile.router, diagnostic.router, career_map.router, development.router, activity.router, assistant.router):
    app.include_router(router, prefix="/api")

"""Private FastAPI app for the RDS Career Atlas web frontend.

Authentication is real local Google OAuth (authorization-code + PKCE + nonce);
the deterministic mock sign-in seam exists only when
CAREER_AGENT_ENABLE_MOCK_AUTH=true and is never a fallback. Structured endpoints
serve deterministic fixtures and never contact a provider; live model mode
requires MODEL_BASE_URL and MODEL_NAME in the environment, and missing
configuration returns a clear 502.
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

from .routers import auth, calendar, chat, health, jobs, mail, posts, records, resume
from .services.google_oauth import OAuthConfigError, OAuthProtocolError
from .services.inference import EndpointNotConnectedError, ProviderConfigError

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


@app.exception_handler(EndpointNotConnectedError)
async def endpoint_not_connected_handler(_: Request, exc: EndpointNotConnectedError) -> JSONResponse:
    return JSONResponse(status_code=501, content={"detail": str(exc)})


@app.exception_handler(RuntimeError)
async def provider_error_handler(_: Request, exc: RuntimeError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc)})


for router in (auth.router, health.router, chat.router, resume.router, jobs.router, calendar.router, mail.router, posts.router, records.router):
    app.include_router(router, prefix="/api")

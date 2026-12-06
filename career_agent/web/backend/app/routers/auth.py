"""Authentication routes.

Production flow: GET /api/auth/google/start redirects to Google (authorization
code + PKCE + state + nonce); GET /api/auth/google/callback is the only callback,
exchanges the code server-side, validates the ID token, links the account by the
immutable Google subject, creates a rotating hash-only session cookie, and
redirects to the frontend. POST /api/auth/sign-out invalidates the server session.

The legacy mock sign-in endpoints are a test seam only: they respond 404 unless
CAREER_AGENT_ENABLE_MOCK_AUTH=true is set explicitly (never in normal runtime).
"""

from __future__ import annotations

import os
import secrets

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse

from ..db.repository import Repository
from ..dependencies import get_current_user, get_repository, set_session_cookie
from ..security import SESSION_COOKIE, new_token
from ..services import google_oauth
from ..services.google_oauth import OAuthConfigError, OAuthProtocolError

router = APIRouter(prefix="/auth", tags=["auth"])

MOCK_AUTH_ENABLED = lambda: os.environ.get("CAREER_AGENT_ENABLE_MOCK_AUTH", "").strip().lower() == "true"  # noqa: E731


def _safe_next(next_path: str | None) -> str:
    if next_path and next_path.startswith("/") and not next_path.startswith("//"):
        return next_path
    return "/dashboard"


@router.get("/google/start")
def google_start(
    response: Response,
    repo: Repository = Depends(get_repository),
    next: str | None = Query(default=None),
) -> RedirectResponse:
    settings = google_oauth.oauth_settings()  # raises OAuthConfigError -> 503, never falls back to mock
    state = new_token()
    verifier, challenge = google_oauth.make_pkce_pair()
    nonce = new_token()
    repo.create_oauth_state(state, verifier, nonce, _safe_next(next))
    url = google_oauth.build_authorization_url(settings, state, challenge, nonce, _safe_next(next))
    return RedirectResponse(url, status_code=302)


@router.get("/google/callback")
def google_callback(
    response: Response,
    repo: Repository = Depends(get_repository),
    code: str = Query(...),
    state: str = Query(...),
) -> RedirectResponse:
    settings = google_oauth.oauth_settings()
    stored = repo.consume_oauth_state(state)
    if stored is None:
        raise OAuthProtocolError("Unknown, expired, or replayed OAuth state.")
    try:
        # temp_verifier is the short-lived server-only PKCE verifier kept with the
        # state row; both are deleted once the callback resolves (success or failure).
        token_response = google_oauth.exchange_code(settings, code, stored["temp_verifier"])
        id_token = token_response.get("id_token")
        if not id_token:
            raise OAuthProtocolError("Google token response contained no ID token.")
        claims = google_oauth.verify_id_token(id_token, settings["client_id"], stored["nonce"])
        user = repo.ensure_user_with_identity(
            "google", claims["sub"], str(claims.get("email", "")), str(claims.get("name", claims.get("email", "User")))
        )
        token = repo.create_session(user["id"])
    finally:
        repo.delete_oauth_state(stored["state_hash"])
    target = RedirectResponse(
        f"{settings['frontend_origin']}{stored['next_path'] if stored['next_path'].startswith('/') else '/dashboard'}",
        status_code=302,
    )
    set_session_cookie(target, token, settings["secure_cookies"])
    return target


@router.post("/sign-out")
def sign_out(request: Request, response: Response, repo: Repository = Depends(get_repository)):
    token = request.cookies.get(SESSION_COOKIE)
    signed_out = bool(token) and repo.delete_session(token)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"signed_out": signed_out}


@router.get("/me")
def me(user: dict = Depends(get_current_user)):
    return {"name": user["name"], "email": user["email"]}


# --- gated test seam: never enabled in normal local runtime ---


@router.post("/mock-sign-in")
def mock_sign_in(body: dict, response: Response, repo: Repository = Depends(get_repository)):
    if not MOCK_AUTH_ENABLED():
        return Response(status_code=404)
    from ..record_schemas import MockSignIn

    parsed = MockSignIn.model_validate(body)
    user = repo.ensure_user(parsed.email.strip().lower(), parsed.name.strip())
    token = repo.create_session(user["id"])
    set_session_cookie(response, token, secure=False)
    return {"name": user["name"], "email": user["email"]}


@router.post("/mock-sign-out")
def mock_sign_out(request: Request, response: Response, repo: Repository = Depends(get_repository)):
    if not MOCK_AUTH_ENABLED():
        return Response(status_code=404)
    token = request.cookies.get(SESSION_COOKIE)
    signed_out = bool(token) and repo.delete_session(token)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"signed_out": signed_out}

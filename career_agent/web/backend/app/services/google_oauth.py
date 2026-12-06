"""Google OAuth 2.0 authorization-code flow with PKCE, state, and nonce.

All configuration is read from environment variables at request time and is
never logged, returned, or sent to the frontend:
GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_OAUTH_REDIRECT_URI,
FRONTEND_ORIGIN, APP_SESSION_SECRET.
"""

from __future__ import annotations

import base64
import time
from urllib.parse import urlencode, urlparse

import httpx
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
CALLBACK_PATH = "/api/auth/google/callback"
ALLOWED_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}
SCOPES = "openid email profile"
STATE_TTL_SECONDS = 600


class OAuthConfigError(RuntimeError):
    """Raised when OAuth configuration is missing or invalid; mapped to 503."""


class OAuthProtocolError(RuntimeError):
    """Raised when the callback/state/token validation fails; mapped to 400."""


def oauth_settings() -> dict:
    import os

    client_id = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
    redirect_uri = os.environ.get("GOOGLE_OAUTH_REDIRECT_URI", "").strip()
    frontend_origin = os.environ.get("FRONTEND_ORIGIN", "").strip().rstrip("/")
    if not client_id or not client_secret or not redirect_uri or not frontend_origin:
        raise OAuthConfigError(
            "Google OAuth is not configured: set GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, "
            "GOOGLE_OAUTH_REDIRECT_URI, and FRONTEND_ORIGIN server-side."
        )
    parsed = urlparse(redirect_uri)
    if parsed.scheme not in ("http", "https") or parsed.path != CALLBACK_PATH:
        raise OAuthConfigError(
            f"GOOGLE_OAUTH_REDIRECT_URI must point at the {CALLBACK_PATH} route; got a different value."
        )
    frontend = urlparse(frontend_origin)
    if frontend.scheme != "https" and frontend.hostname not in ("localhost", "127.0.0.1"):
        raise OAuthConfigError("Production configuration requires FRONTEND_ORIGIN over HTTPS (Secure cookies).")
    if len(os.environ.get("APP_SESSION_SECRET", "")) < 32:
        raise OAuthConfigError("APP_SESSION_SECRET is missing or too short (>= 32 chars required).")
    return {
        "client_id": client_id,
        "client_secret": client_secret,
        "redirect_uri": redirect_uri,
        "frontend_origin": frontend_origin,
        "secure_cookies": frontend.scheme == "https",
    }


def build_authorization_url(settings: dict, state: str, code_challenge: str, nonce: str, next_path: str) -> str:
    query = urlencode(
        {
            "client_id": settings["client_id"],
            "redirect_uri": settings["redirect_uri"],
            "response_type": "code",
            "scope": SCOPES,
            "state": state,
            "nonce": nonce,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
            "access_type": "online",
            "prompt": "select_account",
        }
    )
    return f"{GOOGLE_AUTH_URL}?{query}"


def make_pkce_pair() -> tuple[str, str]:
    import hashlib
    import secrets

    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode("ascii")
    return verifier, challenge


def exchange_code(settings: dict, code: str, code_verifier: str) -> dict:
    """Exchange the authorization code server-side. Returns Google's token response.

    Tests monkeypatch this function; it is the only place the code/verifier are used.
    """
    try:
        response = httpx.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings["client_id"],
                "client_secret": settings["client_secret"],
                "code": code,
                "code_verifier": code_verifier,
                "redirect_uri": settings["redirect_uri"],
                "grant_type": "authorization_code",
            },
            timeout=30.0,
        )
        response.raise_for_status()
        return response.json()
    except (httpx.HTTPError, ValueError) as error:
        raise OAuthProtocolError(f"Google token exchange failed: {error}") from error


def verify_id_token(id_token_str: str, client_id: str, expected_nonce: str) -> dict:
    """Cryptographically verify the ID token with the google-auth library.

    `google.oauth2.id_token.verify_oauth2_token` verifies the RS256 signature
    against Google's published signing keys and checks issuer, audience, and
    expiry; unsigned, self-signed, forged, or malformed tokens are rejected there.
    On top of that we require the nonce and a verified email. Tests monkeypatch
    `google_id_token.verify_oauth2_token` — no real network request.
    Never returns the raw token — only the validated claims.
    """
    try:
        claims = google_id_token.verify_oauth2_token(
            id_token_str, google_requests.Request(), client_id
        )
    except Exception as error:
        raise OAuthProtocolError(f"ID token signature/claim verification failed: {error}") from error
    if claims.get("iss") not in ALLOWED_ISSUERS:
        raise OAuthProtocolError("ID token issuer is not Google.")
    if claims.get("aud") != client_id:
        raise OAuthProtocolError("ID token audience does not match this client.")
    exp = claims.get("exp")
    if not isinstance(exp, (int, float)) or exp <= time.time():
        raise OAuthProtocolError("ID token is expired or has no expiry.")
    if claims.get("nonce") != expected_nonce:
        raise OAuthProtocolError("ID token nonce mismatch.")
    if claims.get("email_verified") not in (True, "true"):
        raise OAuthProtocolError("ID token email is not verified.")
    if not claims.get("sub"):
        raise OAuthProtocolError("ID token has no subject.")
    return claims

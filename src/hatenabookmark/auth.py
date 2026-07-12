"""OAuth 1.0a authentication flow for the Hatena Bookmark REST API.

Three-step flow:
  1. Request Token  -> POST https://www.hatena.ne.jp/oauth/initiate
  2. Authorize URL   -> user visits URL, grants permission, receives verifier
  3. Access Token    -> POST https://www.hatena.ne.jp/oauth/token

This module is transport-only. The interactive prompt and persistence
live in the CLI layer; the public functions here accept a verifier
string so the flow can also be scripted or tested without a TTY.

References:
- https://developer.hatena.ne.jp/ja/documents/bookmark/apis/rest/
- https://www.hatena.ne.jp/oauth/develop
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import parse_qs

from requests_oauthlib import OAuth1Session

REQUEST_TOKEN_URL = "https://www.hatena.ne.jp/oauth/initiate"
AUTHORIZE_URL = "https://www.hatena.ne.jp/oauth/authorize"
ACCESS_TOKEN_URL = "https://www.hatena.ne.jp/oauth/token"

# Out-of-band callback: the verifier is shown to the user by Hatena's
# authorization page rather than redirected to a local server.
OAUTH_CALLBACK = "oob"

# Scopes required by the new REST API at bookmark.hatenaapis.com.
# `read_public` is required for GET /my/bookmark and GET /entry.
# `write_public` is required for POST/DELETE /my/bookmark.
# `read_private` / `write_private` would be needed for private bookmarks.
OAUTH_SCOPES = "read_public,write_public"


@dataclass
class OAuthToken:
    """An OAuth 1.0a token pair."""

    key: str
    secret: str


class AuthenticationError(RuntimeError):
    """Raised when OAuth flow fails (network error, non-200, etc.)."""


def _parse_token_response(text: str) -> OAuthToken:
    """Parse the standard OAuth 1.0a x-www-form-urlencoded response body."""
    data = parse_qs(text)
    if "oauth_token" not in data or "oauth_token_secret" not in data:
        raise AuthenticationError(f"OAuth response missing token fields: {text[:200]!r}")
    return OAuthToken(
        key=data["oauth_token"][0],
        secret=data["oauth_token_secret"][0],
    )


def get_request_token(
    consumer_key: str,
    consumer_secret: str,
    *,
    user_agent: str | None = None,
    timeout: float = 30.0,
) -> OAuthToken:
    """Step 1: obtain a temporary request token from Hatena.

    The returned token is single-use; it must be exchanged for an access
    token in step 3 once the user has authorized it.
    """
    session = OAuth1Session(
        consumer_key,
        client_secret=consumer_secret,
        callback_uri=OAUTH_CALLBACK,
    )
    if user_agent:
        session.headers["User-Agent"] = user_agent
    try:
        # The new API requires explicit scopes. Pass them as a query
        # parameter on the request token endpoint, otherwise the resulting
        # access token will have zero scopes and the API will reject all
        # calls with 403 "scope is required".
        resp = session.post(
            REQUEST_TOKEN_URL,
            params={"scope": OAUTH_SCOPES},
            timeout=timeout,
        )
    except Exception as exc:  # network errors etc.
        raise AuthenticationError(f"Request token request failed: {exc}") from exc
    if resp.status_code != 200:
        raise AuthenticationError(
            f"Request token failed: HTTP {resp.status_code}: {resp.text[:200]!r}"
        )
    return _parse_token_response(resp.text)


def get_authorize_url(request_token_key: str) -> str:
    """Step 2: build the URL the user must visit to grant access.

    The page will display a verifier (PIN) the user must copy back to
    the CLI to complete the flow.
    """
    return f"{AUTHORIZE_URL}?oauth_token={request_token_key}"


def get_access_token(
    consumer_key: str,
    consumer_secret: str,
    request_token: OAuthToken,
    verifier: str,
    *,
    user_agent: str | None = None,
    timeout: float = 30.0,
) -> OAuthToken:
    """Step 3: exchange a request token for a long-lived access token."""
    if not verifier:
        raise AuthenticationError("verifier must not be empty")
    session = OAuth1Session(
        consumer_key,
        client_secret=consumer_secret,
        resource_owner_key=request_token.key,
        resource_owner_secret=request_token.secret,
        verifier=verifier,
    )
    if user_agent:
        session.headers["User-Agent"] = user_agent
    try:
        resp = session.post(ACCESS_TOKEN_URL, timeout=timeout)
    except Exception as exc:
        raise AuthenticationError(f"Access token request failed: {exc}") from exc
    if resp.status_code != 200:
        raise AuthenticationError(
            f"Access token failed: HTTP {resp.status_code}: {resp.text[:200]!r}"
        )
    return _parse_token_response(resp.text)


def make_authenticated_session(
    consumer_key: str,
    consumer_secret: str,
    access_token_key: str,
    access_token_secret: str,
    *,
    user_agent: str | None = None,
) -> OAuth1Session:
    """Build an OAuth1Session pre-loaded with full credentials.

    Used by the API client for calls that require authentication.
    """
    session = OAuth1Session(
        consumer_key,
        client_secret=consumer_secret,
        resource_owner_key=access_token_key,
        resource_owner_secret=access_token_secret,
    )
    if user_agent:
        session.headers["User-Agent"] = user_agent
    return session

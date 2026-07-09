"""Tests for hatenabookmark.auth (OAuth 1.0a flow)."""

from __future__ import annotations

import responses

from hatenabookmark.auth import (
    ACCESS_TOKEN_URL,
    REQUEST_TOKEN_URL,
    AuthenticationError,
    OAuthToken,
    get_access_token,
    get_authorize_url,
    get_request_token,
)

CK = "ck_test_12345678"
CS = "cs_test_abcdefgh"
USER_AGENT = "test/1.0 (test@example.com)"


@responses.activate
def test_get_request_token_success() -> None:
    responses.add(
        responses.POST,
        REQUEST_TOKEN_URL,
        body="oauth_token=rt_abc&oauth_token_secret=rts_xyz",
        status=200,
    )
    tok = get_request_token(CK, CS, user_agent=USER_AGENT)
    assert tok == OAuthToken(key="rt_abc", secret="rts_xyz")
    assert responses.calls[0].request.headers.get("User-Agent") == USER_AGENT.encode()


@responses.activate
def test_get_request_token_401_raises() -> None:
    responses.add(responses.POST, REQUEST_TOKEN_URL, status=401, body="unauthorized")
    import pytest

    with pytest.raises(AuthenticationError, match="HTTP 401"):
        get_request_token(CK, CS)


@responses.activate
def test_get_request_token_missing_fields_raises() -> None:
    responses.add(
        responses.POST,
        REQUEST_TOKEN_URL,
        body="garbage=1",
        status=200,
    )
    import pytest

    with pytest.raises(AuthenticationError, match="missing token fields"):
        get_request_token(CK, CS)


def test_get_authorize_url() -> None:
    assert (
        get_authorize_url("rt_abc") == "https://www.hatena.ne.jp/oauth/authorize?oauth_token=rt_abc"
    )


@responses.activate
def test_get_access_token_success() -> None:
    responses.add(
        responses.POST,
        ACCESS_TOKEN_URL,
        body="oauth_token=at_final&oauth_token_secret=ats_final",
        status=200,
    )
    req = OAuthToken(key="rt_abc", secret="rts_xyz")
    tok = get_access_token(CK, CS, req, "verifier_123", user_agent=USER_AGENT)
    assert tok == OAuthToken(key="at_final", secret="ats_final")


def test_get_access_token_empty_verifier() -> None:
    import pytest

    with pytest.raises(AuthenticationError, match="verifier"):
        get_access_token(CK, CS, OAuthToken("a", "b"), "")


@responses.activate
def test_get_access_token_401_raises() -> None:
    responses.add(responses.POST, ACCESS_TOKEN_URL, status=401, body="bad")
    import pytest

    with pytest.raises(AuthenticationError, match="HTTP 401"):
        get_access_token(CK, CS, OAuthToken("a", "b"), "v")

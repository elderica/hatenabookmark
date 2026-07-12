"""Client for the Hatena Bookmark REST API.

All endpoints now require OAuth 1.0a (read_public / write_public scope).

Authenticated endpoints (OAuth 1.0a):
  GET    /rest/1/my/bookmark?url=...   -> get a bookmark (per URL)
  POST   /rest/1/my/bookmark           -> add or update a bookmark
  DELETE /rest/1/my/bookmark?url=...   -> delete a bookmark
  GET    /rest/1/entry?url=...         -> public entry info (OAuth-gated)

NOTE: the new API has no list-all-bookmarks endpoint. Calling
`list_bookmarks()` will raise NotImplementedError. There is no
replacement at this time; use `get` for individual URLs.

Reference: https://developer.hatena.ne.jp/ja/documents/bookmark/apis/rest/
"""

from __future__ import annotations

from typing import Any

import requests
from requests_oauthlib import OAuth1Session

from .auth import make_authenticated_session
from .config import Config

BASE_URL = "https://bookmark.hatenaapis.com/rest/1"
# The bookmark-count endpoints live at a different path prefix
# (`/count/...`, NOT under `/rest/1/`) and are public (no OAuth, no
# scope required). Documented at
# https://developer.hatena.ne.jp/ja/documents/bookmark/apis/getcount
COUNTS_BASE_URL = "https://bookmark.hatenaapis.com/count"
DEFAULT_TIMEOUT = 30.0

# Hatena limits tags to 10 per bookmark.
MAX_TAGS = 10
# The /count/entries endpoint accepts at most 50 URLs per request.
MAX_COUNTS_URLS = 50


class APIError(RuntimeError):
    """Raised for non-2xx responses or network errors from the API."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class NotAuthenticatedError(APIError):
    """Raised when an authenticated call is made without valid credentials."""


class AlreadyBookmarkedError(APIError):
    """Reserved for future use; the new API does not return 409.

    Kept as an empty stub for backwards compatibility with code that
    imports the symbol. The new API's POST /my/bookmark simply updates
    the existing bookmark instead of returning a conflict.
    """

    def __init__(self, url: str) -> None:
        super().__init__(f"URL already bookmarked: {url}", status_code=409)
        self.url = url


# ---------- public-ish endpoints (now require OAuth in the new API) ----------


def get_entry(config: Config, url: str) -> dict[str, Any]:
    """Get bookmark count + tags for a single URL.

    In the new API this endpoint is OAuth-gated (read_public scope required),
    so we use the authenticated session.
    """
    session = _auth_session(config)
    resp = session.get(
        f"{BASE_URL}/entry",
        params={"url": url},
        timeout=DEFAULT_TIMEOUT,
    )
    if resp.status_code != 200:
        raise APIError(
            f"GET /entry failed: HTTP {resp.status_code}: {resp.text[:200]!r}",
            status_code=resp.status_code,
        )
    return resp.json()


def get_counts(urls: list[str], user_agent: str) -> dict[str, int]:
    """Get bookmark counts for many URLs.

    Public endpoint at https://bookmark.hatenaapis.com/count/entries;
    no OAuth required. Returns a mapping of URL -> bookmark count.
    Max 50 URLs per request; 414 Request-URI Too Large if exceeded.
    Marked as an experimental API by Hatena, so behaviour may change
    or break without notice.
    """
    if not urls:
        return {}
    if len(urls) > MAX_COUNTS_URLS:
        raise ValueError(f"Too many URLs: {len(urls)} (max {MAX_COUNTS_URLS})")
    # /count/entries expects repeated `url` query parameters.
    resp = requests.get(
        f"{COUNTS_BASE_URL}/entries",
        params=[("url", u) for u in urls],
        headers={"User-Agent": user_agent},
        timeout=DEFAULT_TIMEOUT,
    )
    if resp.status_code != 200:
        raise APIError(
            f"GET /count/entries failed: HTTP {resp.status_code}: {resp.text[:200]!r}",
            status_code=resp.status_code,
        )
    return resp.json()


# ---------- authenticated helpers ----------


def _auth_session(config: Config) -> OAuth1Session:
    if not config.has_consumer:
        raise NotAuthenticatedError(
            "Consumer key/secret not configured. Set in config or "
            "HATENA_CONSUMER_KEY / HATENA_CONSUMER_SECRET env vars."
        )
    if not config.has_access_token:
        raise NotAuthenticatedError("Access token not configured. Run `hatenabookmark auth setup`.")
    return make_authenticated_session(
        config.consumer_key,
        config.consumer_secret,
        config.access_token,
        config.access_token_secret,
        user_agent=config.user_agent,
    )


# ---------- authenticated endpoints ----------


def add_bookmark(
    config: Config,
    url: str,
    *,
    comment: str | None = None,
    tags: list[str] | None = None,
    private: bool | None = None,
    post_twitter: bool | None = None,
) -> dict[str, Any]:
    """Add or update a bookmark for the authenticated user.

    The new API uses query parameters (NOT form-encoded body) for POST.
    The endpoint returns the bookmark object on both create and update;
    there is no 409 conflict in the new API. Tags must be sent as
    multiple `tags` query parameters (tags=a&tags=b), not a single
    comma-separated value, otherwise the API stores them as one tag.
    """
    session = _auth_session(config)
    # Build a list of (key, value) tuples so we can repeat the `tags`
    # key once per tag (the requests library turns a list value for a
    # single key into repeated query params, but the explicit form is
    # clearer and easier to assert in tests).
    params: list[tuple[str, str]] = [("url", url)]
    if comment is not None:
        params.append(("comment", comment))
    if tags is not None:
        if len(tags) > MAX_TAGS:
            raise ValueError(f"Too many tags: {len(tags)} (max {MAX_TAGS})")
        for t in tags:
            params.append(("tags", t))
    if private is not None:
        params.append(("private", "1" if private else ""))
    if post_twitter is not None:
        params.append(("post_twitter", "1" if post_twitter else ""))

    resp = session.post(
        f"{BASE_URL}/my/bookmark",
        params=params,
        timeout=DEFAULT_TIMEOUT,
    )
    if not (200 <= resp.status_code < 300):
        raise APIError(
            f"POST /my/bookmark failed: HTTP {resp.status_code}: {resp.text[:200]!r}",
            status_code=resp.status_code,
        )
    return resp.json() if resp.text else {}


def list_bookmarks(
    config: Config,
    *,
    tag: str | None = None,
    limit: int = 20,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """List the authenticated user's bookmarks.

    DEPRECATED: the new REST API at bookmark.hatenaapis.com has no
    list-all-bookmarks endpoint. GET /my/bookmark requires a `url`
    parameter; without it the API returns HTTP 400. Use `get` for
    individual URLs. Kept as a stub for backwards compatibility so
    older scripts that import the symbol do not break; calling it
    will raise NotImplementedError.
    """
    raise NotImplementedError(
        "list_bookmarks is not supported by the new Hatena Bookmark API "
        "(https://bookmark.hatenaapis.com/rest/1). The endpoint requires a "
        "`url` parameter and there is no documented list-all-bookmarks "
        "operation. Use `hatenabookmark get <url>` for individual URLs."
    )


def delete_bookmark(config: Config, url: str) -> None:
    """Delete a bookmark by URL.

    The new API returns 204 No Content on successful delete.
    """
    session = _auth_session(config)
    resp = session.delete(
        f"{BASE_URL}/my/bookmark",
        params={"url": url},
        timeout=DEFAULT_TIMEOUT,
    )
    if resp.status_code == 404:
        raise APIError(f"Bookmark not found: {url}", status_code=404)
    if not (200 <= resp.status_code < 300):
        raise APIError(
            f"DELETE /my/bookmark failed: HTTP {resp.status_code}: {resp.text[:200]!r}",
            status_code=resp.status_code,
        )


def build_authorize_url_for_config(config: Config) -> str:
    """Convenience: build the authorize URL for the current consumer key.

    Used by `auth setup` to print the URL the user should visit.
    """
    if not config.has_consumer:
        raise NotAuthenticatedError("Consumer key/secret not configured.")
    return f"https://www.hatena.ne.jp/oauth/authorize?oauth_token={config.consumer_key}"


__all__ = [
    "BASE_URL",
    "COUNTS_BASE_URL",
    "MAX_TAGS",
    "MAX_COUNTS_URLS",
    "APIError",
    "NotAuthenticatedError",
    "add_bookmark",
    "delete_bookmark",
    "get_counts",
    "get_entry",
]

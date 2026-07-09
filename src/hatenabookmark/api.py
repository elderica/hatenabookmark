"""Client for the Hatena Bookmark REST API.

Public endpoints (no auth):
  GET /api/v1/entry     -> info for a single URL
  GET /api/v1/counts    -> bookmark counts for many URLs

Authenticated endpoints (OAuth 1.0a):
  GET    /api/v1/entries     -> list the user's bookmarks
  POST   /api/v1/entries     -> add or update a bookmark
  DELETE /api/v1/entries     -> delete a bookmark

Reference: https://developer.hatena.ne.jp/ja/documents/bookmark/apis/rest/
"""

from __future__ import annotations

from typing import Any

import requests
from requests_oauthlib import OAuth1Session

from .auth import make_authenticated_session
from .config import Config

BASE_URL = "https://bookmark.hatena.ne.jp/api/v1"
DEFAULT_TIMEOUT = 30.0

# Hatena limits tags to 10 per bookmark.
MAX_TAGS = 10


class APIError(RuntimeError):
    """Raised for non-2xx responses or network errors from the API."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class NotAuthenticatedError(APIError):
    """Raised when an authenticated call is made without valid credentials."""


class AlreadyBookmarkedError(APIError):
    """Raised on POST /entries when the user has already bookmarked the URL.

    Status 409 is the documented "Conflict" response.
    """

    def __init__(self, url: str) -> None:
        super().__init__(f"URL already bookmarked: {url}", status_code=409)
        self.url = url


# ---------- public (unauthenticated) endpoints ----------


def get_entry(url: str, user_agent: str) -> dict[str, Any]:
    """Get bookmark count + tags for a single URL (public endpoint)."""
    resp = requests.get(
        f"{BASE_URL}/entry",
        params={"url": url},
        headers={"User-Agent": user_agent},
        timeout=DEFAULT_TIMEOUT,
    )
    if resp.status_code != 200:
        raise APIError(
            f"GET /entry failed: HTTP {resp.status_code}: {resp.text[:200]!r}",
            status_code=resp.status_code,
        )
    return resp.json()


def get_counts(urls: list[str], user_agent: str) -> dict[str, int]:
    """Get bookmark counts for many URLs (public endpoint).

    Returns a mapping of URL -> bookmark count.
    """
    if not urls:
        return {}
    # /counts expects repeated `url` query parameters, not a comma list.
    resp = requests.get(
        f"{BASE_URL}/counts",
        params=[("url", u) for u in urls],
        headers={"User-Agent": user_agent},
        timeout=DEFAULT_TIMEOUT,
    )
    if resp.status_code != 200:
        raise APIError(
            f"GET /counts failed: HTTP {resp.status_code}: {resp.text[:200]!r}",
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
    """Add or update a bookmark for the authenticated user."""
    session = _auth_session(config)
    data: dict[str, str] = {"url": url}
    if comment is not None:
        data["comment"] = comment
    if tags is not None:
        if len(tags) > MAX_TAGS:
            raise ValueError(f"Too many tags: {len(tags)} (max {MAX_TAGS})")
        data["tags"] = ",".join(tags)
    if private is not None:
        data["private"] = "1" if private else ""
    if post_twitter is not None:
        data["post_twitter"] = "1" if post_twitter else ""

    resp = session.post(
        f"{BASE_URL}/entries",
        data=data,
        timeout=DEFAULT_TIMEOUT,
    )
    if resp.status_code == 409:
        raise AlreadyBookmarkedError(url)
    if not (200 <= resp.status_code < 300):
        raise APIError(
            f"POST /entries failed: HTTP {resp.status_code}: {resp.text[:200]!r}",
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

    `tag` filters by tag, `limit` caps results (1-100), `offset` paginates.
    """
    if not 1 <= limit <= 100:
        raise ValueError(f"limit must be 1..100, got {limit}")
    session = _auth_session(config)
    params: dict[str, str] = {"limit": str(limit), "offset": str(offset)}
    if tag:
        params["tag"] = tag
    resp = session.get(
        f"{BASE_URL}/entries",
        params=params,
        timeout=DEFAULT_TIMEOUT,
    )
    if not (200 <= resp.status_code < 300):
        raise APIError(
            f"GET /entries failed: HTTP {resp.status_code}: {resp.text[:200]!r}",
            status_code=resp.status_code,
        )
    return resp.json()


def delete_bookmark(config: Config, url: str) -> None:
    """Delete a bookmark by URL."""
    session = _auth_session(config)
    resp = session.delete(
        f"{BASE_URL}/entries",
        params={"url": url},
        timeout=DEFAULT_TIMEOUT,
    )
    if resp.status_code == 404:
        raise APIError(f"Bookmark not found: {url}", status_code=404)
    if not (200 <= resp.status_code < 300):
        raise APIError(
            f"DELETE /entries failed: HTTP {resp.status_code}: {resp.text[:200]!r}",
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
    "MAX_TAGS",
    "APIError",
    "AlreadyBookmarkedError",
    "NotAuthenticatedError",
    "add_bookmark",
    "delete_bookmark",
    "get_counts",
    "get_entry",
    "list_bookmarks",
]

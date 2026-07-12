"""Tests for hatenabookmark.api (Hatena Bookmark REST client)."""

from __future__ import annotations

import pytest
import responses

from hatenabookmark.api import (
    BASE_URL,
    APIError,
    NotAuthenticatedError,
    add_bookmark,
    delete_bookmark,
    get_counts,
    get_entry,
    list_bookmarks,
)
from hatenabookmark.config import Config

UA = "test/1.0 (test@example.com)"


def _cfg(tmp_path) -> Config:
    return Config(
        config_path=tmp_path / "config.toml",
        consumer_key="ck_test_12345678",
        consumer_secret="cs_test_abcdefgh",
        access_token="at_test_xyz",
        access_token_secret="ats_test_zyxw",
        user_agent=UA,
    )


# ---------- entry endpoint (OAuth-gated in the new API) ----------


@responses.activate
def test_get_entry_success(tmp_path) -> None:
    body = {
        "url": "https://example.com",
        "title": "Example",
        "count": 42,
        "tags": [{"tag": "tech", "count": 5}],
    }
    responses.add(
        responses.GET,
        f"{BASE_URL}/entry",
        json=body,
        status=200,
    )
    cfg = _cfg(tmp_path)
    out = get_entry(cfg, "https://example.com")
    assert out == body
    # The new API requires OAuth even for the entry endpoint.
    assert "Authorization" in responses.calls[0].request.headers


@responses.activate
def test_get_entry_404_raises(tmp_path) -> None:
    responses.add(responses.GET, f"{BASE_URL}/entry", status=404, body="not found")
    cfg = _cfg(tmp_path)
    with pytest.raises(APIError, match="HTTP 404"):
        get_entry(cfg, "https://example.com")


@responses.activate
def test_get_counts_success(tmp_path) -> None:
    body = {
        "https://example.com/a": 5,
        "https://example.com/b": 12,
    }
    responses.add(
        responses.GET,
        "https://bookmark.hatenaapis.com/count/entries",
        json=body,
        status=200,
    )
    out = get_counts(["https://example.com/a", "https://example.com/b"], UA)
    assert out == body
    # /count/entries expects repeated `url` query parameters
    request_url = responses.calls[0].request.url
    assert "url=https%3A%2F%2Fexample.com%2Fa" in request_url
    assert "url=https%3A%2F%2Fexample.com%2Fb" in request_url


def test_get_counts_empty_returns_empty(tmp_path) -> None:
    # No HTTP call should be made for an empty input
    assert get_counts([], UA) == {}


def test_get_counts_too_many_urls_raises(tmp_path) -> None:
    urls = [f"https://example.com/{i}" for i in range(51)]
    with pytest.raises(ValueError, match="Too many URLs"):
        get_counts(urls, UA)


# ---------- auth-required endpoints ----------


def test_add_bookmark_not_authenticated(tmp_path) -> None:
    cfg = Config(config_path=tmp_path / "c.toml")
    with pytest.raises(NotAuthenticatedError):
        add_bookmark(cfg, "https://example.com")


@responses.activate
def test_add_bookmark_success(tmp_path) -> None:
    # The new API returns 201 on create and 200 on update; both are
    # accepted as success. Use 201 here to mirror the previous test.
    responses.add(
        responses.POST,
        f"{BASE_URL}/my/bookmark",
        json={"permalink": "https://b.hatena.ne.jp/entry/example.com"},
        status=201,
    )
    cfg = _cfg(tmp_path)
    out = add_bookmark(
        cfg,
        "https://example.com",
        comment="hello",
        tags=["tech", "python"],
    )
    assert out["permalink"].startswith("https://")
    # The new API takes parameters as URL query string, NOT a form body.
    request_url = responses.calls[0].request.url
    assert (
        "url=https%3A%2F%2Fexample.com" in request_url
        or "url=https://example.com" in request_url
    )
    assert "comment=hello" in request_url
    # Tags must be sent as multiple repeated `tags` query parameters,
    # NOT a single comma-separated value, otherwise the API stores them
    # as one tag. Verify each tag appears as its own `tags=...` param.
    assert "tags=tech" in request_url
    assert "tags=python" in request_url
    assert "tags=tech%2Cpython" not in request_url
    assert "tags=tech,python" not in request_url


@responses.activate
def test_add_bookmark_update_returns_200(tmp_path) -> None:
    """The new API returns 200 (not 409) when the URL is already bookmarked;
    it simply updates the existing entry.
    """
    responses.add(
        responses.POST,
        f"{BASE_URL}/my/bookmark",
        json={"permalink": "https://b.hatena.ne.jp/entry/example.com"},
        status=200,
    )
    cfg = _cfg(tmp_path)
    out = add_bookmark(cfg, "https://example.com", comment="updated")
    assert out["permalink"].startswith("https://")


@responses.activate
def test_add_bookmark_too_many_tags(tmp_path) -> None:
    cfg = _cfg(tmp_path)
    with pytest.raises(ValueError, match="Too many tags"):
        add_bookmark(cfg, "https://example.com", tags=[f"t{i}" for i in range(11)])


@responses.activate
def test_list_bookmarks_raises_not_implemented(tmp_path) -> None:
    """The new Hatena Bookmark API has no list-all-bookmarks endpoint,
    so list_bookmarks() must raise NotImplementedError unconditionally.
    """
    cfg = _cfg(tmp_path)
    with pytest.raises(NotImplementedError, match="not supported by the new Hatena Bookmark API"):
        list_bookmarks(cfg, tag="tech", limit=5)


@responses.activate
def test_delete_bookmark_success(tmp_path) -> None:
    responses.add(responses.DELETE, f"{BASE_URL}/my/bookmark", status=204)
    cfg = _cfg(tmp_path)
    delete_bookmark(cfg, "https://example.com")
    assert "url=https" in responses.calls[0].request.url


@responses.activate
def test_delete_bookmark_404_raises(tmp_path) -> None:
    responses.add(responses.DELETE, f"{BASE_URL}/my/bookmark", status=404)
    cfg = _cfg(tmp_path)
    with pytest.raises(APIError, match="not found"):
        delete_bookmark(cfg, "https://example.com")

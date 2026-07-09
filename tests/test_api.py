"""Tests for hatenabookmark.api (Hatena Bookmark REST client)."""

from __future__ import annotations

import pytest
import responses

from hatenabookmark.api import (
    BASE_URL,
    AlreadyBookmarkedError,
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


# ---------- public endpoints ----------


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
    out = get_entry("https://example.com", UA)
    assert out == body
    # Public endpoint should not require auth
    assert "Authorization" not in responses.calls[0].request.headers


@responses.activate
def test_get_entry_404_raises(tmp_path) -> None:
    responses.add(responses.GET, f"{BASE_URL}/entry", status=404, body="not found")
    with pytest.raises(APIError, match="HTTP 404"):
        get_entry("https://example.com", UA)


@responses.activate
def test_get_counts_success(tmp_path) -> None:
    body = {
        "https://example.com/a": 5,
        "https://example.com/b": 12,
    }
    responses.add(
        responses.GET,
        f"{BASE_URL}/counts",
        json=body,
        status=200,
    )
    out = get_counts(["https://example.com/a", "https://example.com/b"], UA)
    assert out == body


def test_get_counts_empty_returns_empty(tmp_path) -> None:
    # No HTTP call should be made for an empty input
    assert get_counts([], UA) == {}


# ---------- auth-required endpoints ----------


def test_add_bookmark_not_authenticated(tmp_path) -> None:
    cfg = Config(config_path=tmp_path / "c.toml")
    with pytest.raises(NotAuthenticatedError):
        add_bookmark(cfg, "https://example.com")


@responses.activate
def test_add_bookmark_success(tmp_path) -> None:
    responses.add(
        responses.POST,
        f"{BASE_URL}/entries",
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
    # Verify the form body
    body = responses.calls[0].request.body
    assert b"url=https%3A%2F%2Fexample.com" in body or b"url=https://example.com" in body
    assert b"comment=hello" in body
    assert b"tags=tech%2Cpython" in body or b"tags=tech,python" in body


@responses.activate
def test_add_bookmark_409_raises_already(tmp_path) -> None:
    responses.add(
        responses.POST,
        f"{BASE_URL}/entries",
        status=409,
        body="conflict",
    )
    cfg = _cfg(tmp_path)
    with pytest.raises(AlreadyBookmarkedError) as excinfo:
        add_bookmark(cfg, "https://example.com")
    assert excinfo.value.status_code == 409


@responses.activate
def test_add_bookmark_too_many_tags(tmp_path) -> None:
    cfg = _cfg(tmp_path)
    with pytest.raises(ValueError, match="Too many tags"):
        add_bookmark(cfg, "https://example.com", tags=[f"t{i}" for i in range(11)])


@responses.activate
def test_list_bookmarks_success(tmp_path) -> None:
    body = [
        {
            "url": "https://example.com",
            "title": "Example",
            "count": 10,
            "tags": ["tech"],
        }
    ]
    responses.add(
        responses.GET,
        f"{BASE_URL}/entries",
        json=body,
        status=200,
    )
    cfg = _cfg(tmp_path)
    items = list_bookmarks(cfg, tag="tech", limit=5)
    assert items == body
    assert "tag=tech" in responses.calls[0].request.url
    assert "limit=5" in responses.calls[0].request.url


def test_list_bookmarks_limit_bounds(tmp_path) -> None:
    cfg = _cfg(tmp_path)
    with pytest.raises(ValueError):
        list_bookmarks(cfg, limit=0)
    with pytest.raises(ValueError):
        list_bookmarks(cfg, limit=200)


@responses.activate
def test_delete_bookmark_success(tmp_path) -> None:
    responses.add(responses.DELETE, f"{BASE_URL}/entries", status=200)
    cfg = _cfg(tmp_path)
    delete_bookmark(cfg, "https://example.com")
    assert "url=https" in responses.calls[0].request.url


@responses.activate
def test_delete_bookmark_404_raises(tmp_path) -> None:
    responses.add(responses.DELETE, f"{BASE_URL}/entries", status=404)
    cfg = _cfg(tmp_path)
    with pytest.raises(APIError, match="not found"):
        delete_bookmark(cfg, "https://example.com")

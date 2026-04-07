"""mkgrag_api.settings coverage."""

from __future__ import annotations

import pytest

from mkgrag_api.settings import Settings, get_settings, reset_settings_cache


@pytest.fixture(autouse=True)
def clear_settings_cache() -> None:
    reset_settings_cache()
    yield
    reset_settings_cache()


@pytest.mark.unit
def test_settings_cors_origins_list_strips_and_skips_empty() -> None:
    s = Settings(api_cors_origins=" http://a , ,http://b ")
    assert s.cors_origins_list == ["http://a", "http://b"]


@pytest.mark.unit
def test_get_settings_cached_singleton() -> None:
    a = get_settings()
    b = get_settings()
    assert a is b


@pytest.mark.unit
def test_reset_settings_cache_creates_new_instance() -> None:
    first = get_settings()
    reset_settings_cache()
    second = get_settings()
    assert first is not second


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (True, True),
        ("1", True),
        ("YES", True),
        (" on ", True),
        ("false", False),
        ("0", False),
        ("", False),
    ],
)
def test_neo4j_bolt_auth_disabled_coercion(raw: object, expected: bool) -> None:
    s = Settings(neo4j_bolt_auth_disabled=raw)  # type: ignore[arg-type]
    assert s.neo4j_bolt_auth_disabled is expected


@pytest.mark.unit
def test_neo4j_bolt_auth_disabled_bool_and_none_passthrough() -> None:
    assert Settings(neo4j_bolt_auth_disabled=True).neo4j_bolt_auth_disabled is True
    assert Settings(neo4j_bolt_auth_disabled=False).neo4j_bolt_auth_disabled is False
    assert Settings(neo4j_bolt_auth_disabled=None).neo4j_bolt_auth_disabled is False  # type: ignore[arg-type]


@pytest.mark.unit
def test_settings_neo4j_no_auth_stack_matches_compose_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    """Env combo from .env.example when Docker Neo4j uses ``NEO4J_AUTH=none``."""
    monkeypatch.setenv("NEO4J_URI", "bolt://127.0.0.1:17687")
    monkeypatch.setenv("NEO4J_USER", "neo4j")
    monkeypatch.setenv("NEO4J_PASSWORD", "")
    monkeypatch.setenv("NEO4J_BOLT_AUTH_DISABLED", "1")
    reset_settings_cache()
    s = Settings()
    assert s.neo4j_uri == "bolt://127.0.0.1:17687"
    assert s.neo4j_password == ""
    assert s.neo4j_bolt_auth_disabled is True

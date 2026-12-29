import pytest
from pydantic import ValidationError
from sqlalchemy import create_engine

from app.core.config import Settings
from app.core.database import normalize_database_url


@pytest.mark.parametrize(
    ("database_url", "expected"),
    [
        (
            "postgres://user:password@db.example/expiry",
            "postgresql+psycopg://user:password@db.example/expiry",
        ),
        (
            "postgresql://user:password@db.example/expiry",
            "postgresql+psycopg://user:password@db.example/expiry",
        ),
        (
            "postgresql+psycopg://user:password@db.example/expiry",
            "postgresql+psycopg://user:password@db.example/expiry",
        ),
        ("sqlite:///./expiry.db", "sqlite:///./expiry.db"),
    ],
)
def test_database_url_uses_installed_postgresql_driver(database_url, expected):
    assert normalize_database_url(database_url) == expected


def test_normalized_postgresql_url_uses_psycopg_without_connecting():
    engine = create_engine(
        normalize_database_url("postgresql://test:test@localhost/expiry_test")
    )
    try:
        assert engine.dialect.driver == "psycopg"
    finally:
        engine.dispose()


def test_ollama_model_defaults_to_qwen(monkeypatch):
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)

    settings = Settings(_env_file=None)

    assert settings.ollama_model == "qwen3:1.7b"


def test_product_detector_mode_is_configurable_and_validated():
    settings = Settings(_env_file=None, product_detector_mode="ocr_first")
    assert settings.product_detector_mode == "ocr_first"

    settings = Settings(_env_file=None, product_detector_mode="grounding_dino")
    assert settings.product_detector_mode == "grounding_dino"

    with pytest.raises(ValidationError):
        Settings(_env_file=None, product_detector_mode="automatic")


def test_cross_site_auth_cookie_requires_secure_transport():
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            auth_cookie_secure=False,
            auth_cookie_samesite="none",
        )

    settings = Settings(
        _env_file=None,
        auth_cookie_secure=True,
        auth_cookie_samesite="none",
    )
    assert settings.auth_cookie_secure


@pytest.mark.parametrize(
    "secret",
    ["dev-only-change-me", "replace-with-a-long-random-secret", "   "],
)
def test_production_requires_configured_secret_and_secure_cookie(secret):
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None, app_env="production", jwt_secret=secret)

    with pytest.raises(ValidationError, match="AUTH_COOKIE_SECURE"):
        Settings(
            _env_file=None,
            app_env="production",
            jwt_secret="production-secret",
            auth_cookie_secure=False,
            cors_origin="https://app.example",
        )

    settings = Settings(
        _env_file=None,
        app_env="production",
        jwt_secret="production-secret",
        auth_cookie_secure=True,
        cors_origin="https://app.example",
    )
    assert settings.auth_cookie_secure


def test_production_requires_an_exact_https_cors_origin():
    with pytest.raises(ValidationError, match="CORS_ORIGIN"):
        Settings(
            _env_file=None,
            app_env="production",
            jwt_secret="production-secret",
            auth_cookie_secure=True,
            cors_origin="http://localhost:5173",
        )

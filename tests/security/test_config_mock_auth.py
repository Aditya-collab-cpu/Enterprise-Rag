"""BR-8: mock auth must be refused outside local/test."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

pytestmark = pytest.mark.security


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    """Isolate from the machine's environment (e.g. CI sets AUTH_MODE=mock).

    `_env_file=None` only skips the .env file; real env vars still apply.
    """
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)


@pytest.mark.parametrize("env", ["staging", "prod"])
def test_mock_auth_refused_outside_dev(env):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env=env, auth_mode="mock")


@pytest.mark.parametrize("env", ["local", "test"])
def test_mock_auth_allowed_in_dev(env):
    assert Settings(_env_file=None, app_env=env, auth_mode="mock").auth_mode == "mock"


def test_auth_defaults_to_cognito():
    assert Settings(_env_file=None).auth_mode == "cognito"


def test_password_not_leaked_in_repr():
    s = Settings(_env_file=None, postgres_password="hunter2")
    assert "hunter2" not in repr(s)

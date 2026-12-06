"""BR-8: mock auth must be refused outside local/test."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

pytestmark = pytest.mark.security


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

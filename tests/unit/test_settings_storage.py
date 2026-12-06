"""S3 settings: the access keys are optional as a pair (instance role on EC2)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from tests.factories import make_settings


def test_s3_without_keys_uses_the_default_credential_chain() -> None:
    settings = make_settings(s3_access_key=None, s3_secret_key=None)
    assert settings.s3_access_key is None
    assert settings.s3_secret_key is None


def test_s3_with_both_keys() -> None:
    settings = make_settings(s3_access_key="a", s3_secret_key="b")
    assert (settings.s3_access_key, settings.s3_secret_key) == ("a", "b")


@pytest.mark.parametrize(
    ("overrides", "missing"),
    [
        ({"s3_access_key": "a", "s3_secret_key": None}, "S3_SECRET_KEY"),
        ({"s3_access_key": None, "s3_secret_key": "b"}, "S3_ACCESS_KEY"),
        ({"s3_region": None}, "S3_REGION"),
        ({"s3_bucket": None}, "S3_BUCKET"),
    ],
)
def test_s3_reports_what_is_missing(overrides: dict[str, str | None], missing: str) -> None:
    with pytest.raises(ValidationError, match=missing):
        make_settings(**overrides)

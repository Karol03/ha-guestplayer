import pytest
from app.auth.admin_mode import admin_only_option


@pytest.mark.parametrize(("options", "expected", "warns"), [
    ({}, True, False),
    ({"admin_only": True}, True, False),
    ({"admin_only": False}, False, False),
    ({"admin_only": "false"}, True, True),
    ({"admin_only": 0}, True, True),
    ({"admin_only": None}, True, True),
])
def test_admin_only_option_requires_explicit_boolean_false(options, expected, warns, caplog) -> None:
    assert admin_only_option(options) is expected
    assert ("invalid admin_only option" in caplog.text) is warns

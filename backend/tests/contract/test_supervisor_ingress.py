import io
import json
from unittest.mock import Mock

import pytest
from app.auth import supervisor


@pytest.mark.parametrize(("status", "data", "supported"), [
    (200, {"supervisor": "2026.10.3"}, False),
    (200, {"supervisor": "2026.10.4"}, True),
    (200, {"supervisor": "2026.12.0"}, True),
    (200, {"supervisor": "2027.1.0"}, True),
    (200, {"supervisor": "2026.10.4.dev0"}, False),
    (200, {}, False),
    (401, {"supervisor": "2026.10.4"}, False),
])
def test_admin_ingress_requires_supported_supervisor(monkeypatch, status, data, supported) -> None:
    response = io.BytesIO(json.dumps({"data": data}).encode())
    response.status = status
    connection = Mock()
    connection.getresponse.return_value = response
    monkeypatch.setattr(supervisor.http.client, "HTTPConnection", Mock(return_value=connection))
    monkeypatch.setenv("SUPERVISOR_TOKEN", "test-token")

    assert supervisor.supports_admin_ingress() is supported
    connection.request.assert_called_once_with("GET", "/info", headers={"Authorization": "Bearer test-token"})
    connection.close.assert_called_once()


def test_admin_ingress_stays_disabled_when_supervisor_cannot_be_reached(monkeypatch) -> None:
    connection = Mock()
    connection.request.side_effect = TimeoutError
    monkeypatch.setattr(supervisor.http.client, "HTTPConnection", Mock(return_value=connection))
    monkeypatch.setenv("SUPERVISOR_TOKEN", "test-token")

    assert not supervisor.supports_admin_ingress()
    connection.close.assert_called_once()

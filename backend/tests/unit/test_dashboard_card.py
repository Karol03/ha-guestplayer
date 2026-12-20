import io
import json
import threading
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest
from app import dashboard_card as card
from websockets.sync.server import serve

URL = "/local/guestplayer/guestplayer-player-card.js?addon=abc_guestplayer&v=2"


class HomeAssistant:
    """The part of Home Assistant's WebSocket API that manages dashboard resources."""

    def __init__(self, resources=(), *, yaml=False, safe_mode=False):
        self.resources, self.yaml, self.safe_mode = [dict(r) for r in resources], yaml, safe_mode
        self.writes = []

    def __call__(self, socket):
        socket.send(json.dumps({"type": "auth_required"}))
        if json.loads(socket.recv())["access_token"] != "token":
            socket.send(json.dumps({"type": "auth_invalid"}))
            return
        socket.send(json.dumps({"type": "auth_ok"}))
        for raw in socket:
            message = json.loads(raw)
            kind, result, error = message["type"], None, None
            if kind == "get_config":
                result = {"safe_mode": self.safe_mode}
            elif kind == "lovelace/resources":
                result = [] if self.safe_mode else self.resources
            elif self.yaml:
                error = {"code": "unknown_command"}
            elif kind == "lovelace/resources/create":
                self.writes.append("create")
                self.resources.append({"id": "new", "type": message["res_type"], "url": message["url"]})
            elif kind == "lovelace/resources/update":
                self.writes.append(message["resource_id"])
                next(r for r in self.resources if r["id"] == message["resource_id"]).update(
                    type=message["res_type"], url=message["url"])
            socket.send(json.dumps({"id": message["id"], "type": "result", "success": not error,
                                    "result": result, "error": error}))


@pytest.fixture
def register():
    servers = []

    def run(home, token="token"):
        server = serve(home, "127.0.0.1", 0)
        servers.append(server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        card.register_resource(URL, token, f"ws://127.0.0.1:{server.socket.getsockname()[1]}")

    yield run
    for server in servers:
        server.shutdown()


OTHER = {"id": "other", "type": "module", "url": "/hacsfiles/mini-media-player/bundle.js"}


def test_the_resource_is_created_once(register) -> None:
    home = HomeAssistant([OTHER])
    register(home)
    register(home)
    assert home.resources == [OTHER, {"id": "new", "type": "module", "url": URL}]
    assert home.writes == ["create"]


def test_an_update_replaces_older_and_hand_installed_addresses(register) -> None:
    home = HomeAssistant([
        OTHER, {"id": "hand", "type": "js", "url": "/local/guestplayer-player-card.js?v=2"},
        {"id": "old", "type": "module", "url": URL.replace("v=2", "v=1")},
    ])
    register(home)
    assert home.resources == [OTHER, *({"id": i, "type": "module", "url": URL} for i in ("hand", "old"))]


@pytest.mark.parametrize(("home", "token", "message"), [
    (HomeAssistant(yaml=True), "token", "YAML"),
    (HomeAssistant([{"type": "module", "url": "/local/guestplayer-player-card.js"}], yaml=True), "token", "YAML"),
    (HomeAssistant(safe_mode=True), "token", "safe mode"),
    (HomeAssistant(), "wrong", "refused"),
])
def test_nothing_is_written_when_resources_cannot_be_managed(register, home, token, message) -> None:
    with pytest.raises(card.InstallError, match=message):
        register(home, token)
    assert home.writes == []


def test_the_card_is_copied_and_replaced(tmp_path) -> None:
    source, config = tmp_path / "card.js", tmp_path / "config"
    config.mkdir()
    source.write_text("one")
    assert card.copy_card(source, config) is True
    installed = config / "www/guestplayer" / card.CARD
    assert installed.read_text() == "one"
    first = card.resource_url(source, "abc_guestplayer")
    source.write_text("two")
    assert card.copy_card(source, config) is False
    assert [path.name for path in installed.parent.iterdir()] == [card.CARD]
    assert installed.read_text() == "two"
    second = card.resource_url(source, "abc_guestplayer")
    assert first != second
    assert parse_qs(urlsplit(second).query)["addon"] == ["abc_guestplayer"]


def test_a_missing_configuration_directory_is_reported(tmp_path) -> None:
    with pytest.raises(card.InstallError, match="not mounted"):
        card.copy_card(tmp_path / "card.js", tmp_path / "missing")


@pytest.mark.parametrize(("status", "body", "slug"), [
    (200, {"data": {"slug": "abc_guestplayer"}}, "abc_guestplayer"),
    (200, {"data": {"slug": "../x"}}, None), (200, {"data": {}}, None), (403, {}, None),
])
def test_the_slug_comes_from_supervisor(monkeypatch, status, body, slug) -> None:
    response = io.BytesIO(json.dumps(body).encode())
    response.status = status
    connection = Mock()
    connection.getresponse.return_value = response
    monkeypatch.setattr(card.http.client, "HTTPConnection", Mock(return_value=connection))
    if slug:
        assert card.addon_slug("token") == slug
    else:
        with pytest.raises(card.InstallError):
            card.addon_slug("token")
    connection.close.assert_called_once()


def test_a_failed_registration_names_the_address_to_add_by_hand(tmp_path, monkeypatch) -> None:
    source = tmp_path / "card.js"
    source.write_text("one")
    monkeypatch.setattr(card, "SOURCE", source)
    monkeypatch.setattr(card, "HOME_ASSISTANT_CONFIG", tmp_path)
    monkeypatch.setattr(card, "addon_slug", lambda token: "abc_guestplayer")
    monkeypatch.setattr(card, "register_resource", Mock(side_effect=TimeoutError()))
    monkeypatch.setenv("SUPERVISOR_TOKEN", "secret-token")
    with pytest.raises(card.InstallError, match=r"/local/guestplayer/.*addon=abc_guestplayer") as error:
        card.install()
    assert "secret-token" not in str(error.value)

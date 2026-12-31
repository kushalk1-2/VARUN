import importlib
import io
import sys
import types
import unittest
from unittest.mock import patch

# The route tests do not exercise telemetry, so load the server with a tiny
# monitor stub instead of requiring the optional psutil package in this runtime.
monitor_stub = types.ModuleType("monitor")
monitor_stub.__path__ = []
system_monitor_stub = types.ModuleType("monitor.system_monitor")
system_monitor_stub.get_system_stats = lambda: {}
with patch.dict(sys.modules, {
    "monitor": monitor_stub,
    "monitor.system_monitor": system_monitor_stub,
}):
    SERVER = importlib.import_module("varun_v4_server")
    Handler = SERVER.Handler


class FakeHandler:
    def __init__(self, path="/api/chat/clear", headers=None, body=b"{}"):
        self.path = path
        self.headers = headers or {
            "Host": "127.0.0.1:8765",
            "Origin": "http://127.0.0.1:8765",
            "Content-Type": "application/json",
            "Content-Length": str(len(body)),
        }
        self.rfile = io.BytesIO(body)
        self.sent = None
        self.error = None

    _host_ok = Handler._host_ok
    _api_request_ok = Handler._api_request_ok
    _read_json = Handler._read_json
    _post_clear_chat = Handler._post_clear_chat
    _post_command = Handler._post_command
    _post_action_confirm = Handler._post_action_confirm
    _post_action_cancel = Handler._post_action_cancel

    def _send_json(self, status, value):
        self.sent = (status, value)

    def send_error(self, status, message):
        self.error = (status, message)


class ChatClearRouteTests(unittest.TestCase):
    def test_clear_route_uses_host_and_origin_guards(self):
        wrong_host = FakeHandler(headers={
            "Host": "evil.example",
            "Origin": "http://127.0.0.1:8765",
            "Content-Type": "application/json",
            "Content-Length": "2",
        })
        with patch.object(SERVER.coordinator, "clear_chat") as clear:
            Handler.do_POST(wrong_host)
        self.assertEqual(wrong_host.sent[0], 403)
        clear.assert_not_called()

        wrong_origin = FakeHandler(headers={
            "Host": "127.0.0.1:8765",
            "Origin": "http://evil.example",
            "Content-Type": "application/json",
            "Content-Length": "2",
        })
        with patch.object(SERVER.coordinator, "clear_chat") as clear:
            Handler.do_POST(wrong_origin)
        self.assertEqual(wrong_origin.sent[0], 403)
        clear.assert_not_called()

    def test_clear_route_requires_json_and_clears_after_validation(self):
        non_json_body = b"{}"
        non_json = FakeHandler(headers={
            "Host": "127.0.0.1:8765",
            "Origin": "http://127.0.0.1:8765",
            "Content-Type": "text/plain",
            "Content-Length": str(len(non_json_body)),
        }, body=non_json_body)
        with patch.object(SERVER.coordinator, "clear_chat") as clear:
            Handler.do_POST(non_json)
        self.assertEqual(non_json.sent[0], 415)
        clear.assert_not_called()

        valid = FakeHandler()
        with patch.object(SERVER.coordinator, "clear_chat") as clear, \
             patch.object(SERVER.allowed_actions, "clear_pending") as clear_actions:
            Handler.do_POST(valid)
        clear.assert_called_once_with()
        clear_actions.assert_called_once_with()
        self.assertEqual(valid.sent, (200, {"cleared": True}))


class ActionRouteTests(unittest.TestCase):
    def test_action_confirmation_route_uses_host_origin_and_json_guards(self):
        wrong_host = FakeHandler(path="/api/actions/confirm", headers={
            "Host": "evil.example", "Origin": "http://127.0.0.1:8765",
            "Content-Type": "application/json", "Content-Length": "13",
        }, body=b'{"id":"safe"}')
        wrong_origin = FakeHandler(path="/api/actions/confirm", headers={
            "Host": "127.0.0.1:8765", "Origin": "http://evil.example",
            "Content-Type": "application/json", "Content-Length": "13",
        }, body=b'{"id":"safe"}')
        non_json = FakeHandler(path="/api/actions/confirm", headers={
            "Host": "127.0.0.1:8765", "Origin": "http://127.0.0.1:8765",
            "Content-Type": "text/plain", "Content-Length": "13",
        }, body=b'{"id":"safe"}')
        with patch.object(SERVER.allowed_actions, "confirm") as confirm:
            Handler.do_POST(wrong_host)
            Handler.do_POST(wrong_origin)
            Handler.do_POST(non_json)
        self.assertEqual(wrong_host.sent[0], 403)
        self.assertEqual(wrong_origin.sent[0], 403)
        self.assertEqual(non_json.sent[0], 415)
        confirm.assert_not_called()

        valid_body = b'{"id":"safe"}'
        valid = FakeHandler(path="/api/actions/confirm", body=valid_body)
        valid.headers["Content-Length"] = str(len(valid_body))
        with patch.object(SERVER.allowed_actions, "confirm", return_value={
            "status": "opened", "message": "Opened Google."
        }) as confirm:
            Handler.do_POST(valid)
        confirm.assert_called_once_with("safe")
        self.assertEqual(valid.sent, (200, {"status": "opened", "message": "Opened Google."}))

    def test_user_open_request_returns_confirmation_without_calling_coordinator(self):
        body = b'{"command":"open Google","mode":"individual","agent":"Codex"}'
        handler = FakeHandler(path="/api/command", body=body)
        handler.headers["Content-Length"] = str(len(body))
        pending = {"status": "confirm", "id": "one-use", "label": "Google"}
        with patch.object(SERVER.allowed_actions, "request", return_value=pending), \
             patch.object(SERVER.coordinator, "individual") as individual:
            Handler.do_POST(handler)
        self.assertEqual(handler.sent[0], 200)
        self.assertEqual(handler.sent[1]["action"], {"id": "one-use", "label": "Google"})
        individual.assert_not_called()

    def test_codex_output_never_creates_or_confirms_an_action(self):
        body = b'{"command":"what is a browser?","mode":"individual","agent":"Codex"}'
        handler = FakeHandler(path="/api/command", body=body)
        handler.headers["Content-Length"] = str(len(body))
        with patch.object(SERVER.allowed_actions, "request", return_value=None) as request, \
             patch.object(SERVER.allowed_actions, "confirm") as confirm, \
             patch.object(SERVER.coordinator, "individual", return_value=["I will open YouTube now."]):
            Handler.do_POST(handler)
        request.assert_called_once_with("what is a browser?")
        confirm.assert_not_called()
        self.assertEqual(handler.sent[1]["results"], ["I will open YouTube now."])


if __name__ == "__main__":
    unittest.main()

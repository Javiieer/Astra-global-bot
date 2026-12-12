import json
import threading
import time
import unittest
from http.server import HTTPServer
from urllib.request import Request, urlopen

import bot.server as bot_server
from bot.astra_interface import ActionStatus, LiveAdapter, Position


class LiveHttpWireTests(unittest.TestCase):
    def setUp(self):
        self.original_backend = bot_server.backend
        self.backend = bot_server.BotBackend()
        bot_server.backend = self.backend
        self.server = HTTPServer(("127.0.0.1", 0), bot_server.BotHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base_url = f"http://127.0.0.1:{self.server.server_port}/api/bot"
        self.adapter = LiveAdapter(self.base_url, action_timeout=2, poll_interval=0.02)
        self.backend.record_position(100, 200, 7, 7)
        self.stop_worker = threading.Event()
        self.worker = threading.Thread(target=self._fake_astra, daemon=True)
        self.worker.start()

    def tearDown(self):
        self.stop_worker.set()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.worker.join(timeout=2)
        bot_server.backend = self.original_backend

    def _json_request(self, method, path, body=None):
        raw = json.dumps(body).encode() if body is not None else None
        request = Request(
            self.base_url + path, data=raw, method=method,
            headers={"Content-Type": "application/json"} if raw else {},
        )
        with urlopen(request, timeout=1) as response:
            return json.loads(response.read().decode())

    def _fake_astra(self):
        while not self.stop_worker.is_set():
            try:
                result = self._json_request("GET", "/live/next")
                if result.get("status") == "command":
                    command = result["command"]
                    position = command.get("origin")
                    action_result = "stopped"
                    if command["type"] == "move":
                        position = command["target"]
                        action_result = "moved"
                        self.backend.record_position(
                            position["x"], position["y"], position["z"], position["z"],
                        )
                    self._json_request("POST", "/live/result", {
                        "action_id": command["action_id"],
                        "result": action_result,
                        "position": position,
                    })
            except Exception:
                pass
            time.sleep(0.01)

    def test_live_adapter_command_receipt_and_stop_cross_http_boundary(self):
        result = self.adapter.move(Position(101, 200, 7), "wire-step")
        self.assertTrue(result.confirmed)
        self.assertEqual(result.status, ActionStatus.CONFIRMED)
        self.assertEqual(result.position_after, Position(101, 200, 7))
        stopped = self.adapter.stop()
        self.assertTrue(stopped.confirmed)
        self.assertEqual(stopped.status, ActionStatus.CONFIRMED)


if __name__ == "__main__":
    unittest.main()

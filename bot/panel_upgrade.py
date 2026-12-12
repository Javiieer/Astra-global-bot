"""Temporary loopback bridge for Vite when the existing bot predates NVIDIA."""
import sys
import threading
from http.server import ThreadingHTTPServer

from bot.server import BotHandler, HOST


class UpgradeHandler(BotHandler):
    def do_GET(self):
        if self.path in ("/api/bot/nvidia", "/api/bot/overview"):
            return super().do_GET()
        self.send_error(404)

    def do_POST(self):
        if self.path == "/api/bot/nvidia":
            return super().do_POST()
        self.send_error(404)


if __name__ == "__main__":
    with ThreadingHTTPServer((HOST, 0), UpgradeHandler) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        print(server.server_port, flush=True)
        try:
            sys.stdin.buffer.read()
        finally:
            server.shutdown()

"""Loopback-only, in-memory native map-frame relay for the lab."""
import json
import struct
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAX_FRAME = 4 * 1024 * 1024
TTL = 6.0
PATH = "/api/astra/scene"
PNG = b"\x89PNG\r\n\x1a\n"
IEND = b"\x00\x00\x00\x00IEND\xaeB`\x82"

def valid_frame(body: bytes) -> bool:
    if not (45 <= len(body) <= MAX_FRAME and body.startswith(PNG)
            and body[8:16] == b"\x00\x00\x00\rIHDR" and body.endswith(IEND)):
        return False
    width, height = struct.unpack(">II", body[16:24])
    return 0 < width <= 4096 and 0 < height <= 4096 and width * height <= 8_388_608

class SceneServer(HTTPServer):
    def __init__(self, port: int, panel_port: int):
        self.panel_origin = f"http://127.0.0.1:{panel_port}"
        self.latest: tuple[float, bytes] | None = None
        super().__init__(("127.0.0.1", port), SceneHandler)

class SceneHandler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(3)

    def log_message(self, *args):
        pass

    def respond(self, code, body=b"", content_type="text/plain", *, cors=False):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if cors:
            self.send_header("Access-Control-Allow-Origin", self.server.panel_origin)
            self.send_header("Vary", "Origin")
        self.end_headers()
        if body:
            try:
                self.wfile.write(body)
            except (ConnectionError, TimeoutError):
                pass

    def matching_host(self):
        return self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"

    def do_GET(self):
        if self.path != PATH:
            return self.respond(404)
        if not self.matching_host() or self.headers.get("Origin") != self.server.panel_origin:
            return self.respond(403)
        frame = self.server.latest
        if frame is None or time.monotonic() - frame[0] > TTL:
            self.server.latest = None
            return self.respond(204, cors=True)
        return self.respond(200, frame[1], "image/png", cors=True)

    def do_POST(self):
        if self.path != PATH:
            return self.respond(404)
        if not self.matching_host() or self.headers.get("Origin") is not None:
            return self.respond(403)
        if self.headers.get_content_type() != "image/png" or self.headers.get("Transfer-Encoding"):
            return self.respond(415)
        lengths = self.headers.get_all("Content-Length", [])
        if len(lengths) != 1 or len(lengths[0]) > 8 or not lengths[0].isascii() or not lengths[0].isdigit():
            return self.respond(400)
        length = int(lengths[0])
        if not 45 <= length <= MAX_FRAME:
            return self.respond(413)
        try:
            body = self.rfile.read(length)
        except (ConnectionError, TimeoutError):
            return self.respond(408)
        if len(body) != length or not valid_frame(body):
            return self.respond(400)
        self.server.latest = (time.monotonic(), body)
        return self.respond(204)

if __name__ == "__main__":
    services = json.loads((ROOT / "ports.json").read_text(encoding="utf-8"))["services"]
    with SceneServer(services["astra_scene"], services["panel_react_ts"]) as server:
        print(f"Astra scene at http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()


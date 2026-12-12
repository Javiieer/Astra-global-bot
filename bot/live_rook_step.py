"""Explicit, single-use loopback pilot; no simulated fallback."""
import argparse
import json
import secrets
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.request import urlopen

START = [32097, 32220, 7]
END = [32097, 32219, 7]
PORT = 8112

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-one-step", required=True, type=Path)
    arg = parser.parse_args()
    token = arg.run_one_step.read_text(encoding="ascii").strip()
    if len(token) != 64 or any(c not in "0123456789abcdef" for c in token):
        raise ValueError("Invalid pilot token")
    result = {"mode": "LIVE_PILOT", "id": secrets.token_hex(12), "action": "walk_north",
              "character": "TestQA", "from": START, "expected": END, "status": "WAITING"}
    deadline = time.monotonic() + 45

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def setup(self):
            self.request.settimeout(2)
            super().setup()

        def answer(self, status, payload):
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):
            if (self.path not in ("/poll", "/result") or self.headers.get("Origin") is not None
                    or self.headers.get("Host") != f"127.0.0.1:{PORT}" or time.monotonic() >= deadline):
                return self.answer(403, {})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024 or self.headers.get_content_type() != "application/json":
                    return self.answer(400, {})
                data = json.loads(self.rfile.read(size))
                if (not isinstance(data, dict) or not isinstance(data.get("token"), str)
                        or not secrets.compare_digest(data["token"], token)):
                    return self.answer(403, {})
            except (ValueError, OSError, TypeError):
                return self.answer(400, {})
            if self.path == "/poll":
                if result["status"] == "WAITING" and data.get("pos") == START:
                    result["status"] = "SENT"
                    return self.answer(200, {"id": result["id"], "action": result["action"]})
                return self.answer(200, {})
            if result["status"] != "SENT" or data.get("id") != result["id"]:
                return self.answer(409, {})
            result["observed"] = data.get("pos")
            result["client_status"] = data.get("status")
            result["status"] = "OBSERVED" if data.get("status") == "moved" and data.get("pos") == END else "FAILED"
            return self.answer(200, {})

    with HTTPServer(("127.0.0.1", PORT), Handler) as server:
        server.timeout = 0.5
        while time.monotonic() < deadline and result["status"] in ("WAITING", "SENT"):
            server.handle_request()
    if result["status"] == "OBSERVED":
        for _ in range(8):
            try:
                with urlopen("http://127.0.0.1:8091/api/bot/position", timeout=1) as stream:
                    pos = json.load(stream)["position"]
                    if not pos["stale"] and time.time() - pos["updated_at"] < 4 and [pos[k] for k in ("x","y","z")] == END:
                        result["status"] = "CONFIRMED"
                        break
            except (OSError, ValueError, KeyError, TypeError):
                pass
            time.sleep(0.45)
        if result["status"] == "OBSERVED":
            result["status"] = "UNVERIFIED_TELEMETRY"
    elif result["status"] == "WAITING":
        result["status"] = "NO_CLIENT"
    elif result["status"] == "SENT":
        result["status"] = "NO_RECEIPT"
    result["recorded_at"] = int(time.time())
    folder = Path(__file__).resolve().parents[1] / "data" / "player-tester-reports"
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / ("rook-step-" + result["id"] + ".json")).open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
    print(json.dumps(result))
    return 0 if result["status"] == "CONFIRMED" else 1

if __name__ == "__main__":
    raise SystemExit(main())

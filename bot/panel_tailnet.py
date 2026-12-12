"""Allowlisted, loopback-only gateway for the private React dashboard."""
import http.client
import json
import re
import sys
from pathlib import Path

from bot.quest_mobile import Handler as ReadOnlyHandler, Server
from bot.dashboard import overview

PORT = 8094
MAX_BYTES = 2 * 1024 * 1024
ASSET = re.compile(r"/assets/[A-Za-z0-9_-]+\.(?:js|css)\Z")
READS = {
    "/api/bot/quests": (8091, "/api/bot/quests"),
    "/api/bot/position": (8091, "/api/bot/position"),
    "/supervisor/status": (8092, "/status"),
}
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; "
       "img-src 'self' blob: data:; media-src 'self' blob:; connect-src 'self'; "
       "frame-ancestors 'none'; base-uri 'none'; form-action 'none'")


class Gateway(ReadOnlyHandler):
    def reply(self, status, data=b"", mime="text/plain; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        if status == 405:
            self.send_header("Allow", "GET, HEAD")
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(data)
            except (ConnectionError, TimeoutError):
                pass

    def do_GET(self):
        route = self.path.removeprefix("/panel/") if self.path.startswith("/panel/") else self.path.lstrip("/")
        route = "/" + route
        if route == "/api/bot/overview":
            self.reply(200, json.dumps(overview()).encode("utf-8"), "application/json")
            return
        if route in READS:
            port, path = READS[route]
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1.5)
            try:
                conn.request("GET", path)
                res = conn.getresponse()
                if res.status != 200 or res.getheader("Content-Type", "").split(";")[0] != "application/json":
                    self.reply(503, b"Service unavailable")
                    return
                data = res.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    self.reply(503, b"Service unavailable")
                    return
                self.reply(200, data, "application/json")
            except (OSError, http.client.HTTPException):
                self.reply(503, b"Service unavailable")
            finally:
                conn.close()
            return

        if route == "/":
            name, mime = "index.html", "text/html; charset=utf-8"
        elif ASSET.fullmatch(route):
            name = route[1:]
            mime = "text/javascript; charset=utf-8" if name.endswith(".js") else "text/css; charset=utf-8"
        else:
            self.reply(404)
            return
        dist = self.server.dist
        path = (dist / name).resolve()
        if not path.is_relative_to(dist):
            self.reply(404)
            return
        try:
            with path.open("rb") as stream:
                data = stream.read(MAX_BYTES + 1)
        except OSError:
            self.reply(404)
            return
        if len(data) > MAX_BYTES:
            self.reply(503)
            return
        self.reply(200, data, mime)

    do_HEAD = do_GET
    do_PUT = do_PATCH = do_DELETE = do_POST = ReadOnlyHandler.do_POST


if __name__ == "__main__":
    path = Path(sys.argv[1]).resolve(strict=True)
    if not (path / "index.html").is_file():
        raise SystemExit("React build missing")
    with Server(("127.0.0.1", PORT), Gateway) as server:
        server.dist = path
        server.serve_forever()


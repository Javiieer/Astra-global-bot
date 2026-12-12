"""Private, read-only mobile projection for the lab mission catalog."""
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer

from bot.quest_catalog import public_catalog

PORT = 8095
STATUS = {
    "PENDING_LIVE": ("pending", "Sin verificar"),
    "IN_PROGRESS": ("pending", "En prueba"),
    "COMPLETE": ("green", "Completa"),
    "PILOT_VERIFIED": ("green", "Piloto verificado"),
    "FAILED": ("red", "Falla verificada"),
    "BLOCKED": ("red", "Bloqueada"),
}
STYLE = """
body{margin:0;background:#101820;color:#eaf1f6;font:16px system-ui}
main{max-width:42rem;margin:auto;padding:16px}article,details{padding:14px;margin:12px 0;border:1px solid #4c6574;border-radius:12px}
.badge{display:inline-block;padding:3px 10px;border-radius:1em}.pending{background:#37414a}.green{background:#16613b}.red{background:#8e323e}
li{margin:.35em 0}summary{cursor:pointer}h2{font-size:1.2rem;margin:.2em 0}.small{color:#c0ccd3}
"""


def esc(value):
    return escape(str(value), quote=True)


def render(data):
    pieces = ['<!doctype html><html lang="es"><meta charset="utf-8">',
              '<meta name="viewport" content="width=device-width,initial-scale=1">',
              '<title>Misiones · Astra Global Lab 8.60</title>', '<style>', STYLE, '</style>',
              '<main><h1>Misiones de Global 8.60</h1><p class="small">Laboratorio · Solo lectura</p>']
    for quest in data["quests"]:
        cls, label = STATUS.get(quest["status"], STATUS["PENDING_LIVE"])
        pieces.append(f'<article><h2>{esc(quest["name"])} · {esc(quest["npc_name"])}</h2>')
        pieces.append(f'<p>{esc(quest["area"])}</p><span class="badge {cls}">{label}</span>')
        if quest["detail"]:
            pieces.append(f'<p>{esc(quest["detail"])}</p>')
        pieces.append('<ol>')
        for m in quest["milestones"]:
            pieces.append(f'<li>{esc(m["dialogue_hint"])} ({esc(m["before"])} → {esc(m["after"])})</li>')
        pieces.append('</ol></article>')
    pieces.append(f'<details open><summary>{len(data["discovery"])} candidatos del datapack por revisar</summary><ul>')
    pieces.extend(f'<li>{esc(row["name"])}</li>' for row in data["discovery"])
    pieces.append('</ul></details></main></html>')
    return "".join(pieces).encode("utf-8")


class Server(HTTPServer):
    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(3)
        return sock, addr


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, data=b"", mime="text/plain; charset=utf-8"):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        if status == 405:
            self.send_header("Allow", "GET, HEAD")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        if self.path not in ("/", "/misiones/", "/misiones"):
            self.reply(404)
            return
        try:
            html = render(public_catalog())
        except (OSError, ValueError, RecursionError):
            self.reply(503, b"Catalogo no disponible")
            return
        self.reply(200, html, "text/html; charset=utf-8")

    do_HEAD = do_GET

    def do_POST(self):
        self.reply(405)


if __name__ == "__main__":
    with Server(("127.0.0.1", PORT), Handler) as server:
        server.serve_forever()


"""Local-only web server for the lead desk. Standard library only."""
import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock

WEB = Path(__file__).resolve().parent.parent / "web"
FILES = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"),
         "/app.js": ("app.js", "text/javascript")}


def make_server(pipeline, port):
    lock = Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, payload, kind="application/json"):
            data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src data:")
            self.end_headers()
            self.wfile.write(data)

        def local_host(self):
            # Rejects DNS-rebinding requests that arrive under another host name.
            host = self.headers.get("Host", "").rsplit(":", 1)[0]
            return host in ("127.0.0.1", "localhost")

        def do_GET(self):
            if not self.local_host():
                return self.send(HTTPStatus.FORBIDDEN, {"error": "Forbidden"})
            if self.path == "/api/state":
                with lock:
                    return self.send(200, pipeline.state())
            if self.path in FILES:
                name, kind = FILES[self.path]
                return self.send(200, (WEB / name).read_bytes(), kind)
            self.send(404, {"error": "Not found"})

        def do_POST(self):
            # Requiring JSON blocks cross-site form posts.
            if not self.local_host() or self.headers.get("Content-Type") != "application/json":
                return self.send(HTTPStatus.FORBIDDEN, {"error": "Forbidden"})
            try:
                length = int(self.headers.get("Content-Length", 0))
                if not 0 < length <= 100_000:
                    raise ValueError("Invalid request size")
                data = json.loads(self.rfile.read(length))
                with lock:
                    if self.path == "/api/lead":
                        pipeline.add(data.get("name"), data.get("email"),
                                     data.get("message"), data.get("source", "form"))
                    elif self.path == "/api/follow":
                        pipeline.follow_up(data["id"], data.get("subject"), data.get("body"))
                    elif self.path == "/api/close":
                        pipeline.close(data["id"])
                    elif self.path == "/api/reopen":
                        pipeline.reopen(data["id"])
                    else:
                        return self.send(404, {"error": "Not found"})
                    self.send(200, pipeline.state())
            except (KeyError, ValueError, TypeError, AttributeError) as error:
                self.send(400, {"error": str(error).strip("'\"")})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)

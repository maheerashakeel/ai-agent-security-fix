"""The web page: python -m leadshield.server

Uses only Python's standard library, so there is nothing to install. It serves
one page on this computer only (127.0.0.1) and calls the real assistant code.
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .analysis import analyse, lead_from_dict
from .samples import SAMPLES

PAGE = (Path(__file__).parent / "page.html").read_bytes()
MAX_BODY = 20_000  # a form message is small; refuse anything bigger


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status=200):
        self._send(status, json.dumps(data).encode(), "application/json")

    def do_GET(self):
        if self.path == "/":
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/api/samples":
            self._json({title: {"company": l.company, "email": l.email, "notes": l.notes} for title, l in SAMPLES.items()})
        else:
            self._send(404, b"Not found", "text/plain")

    def do_POST(self):
        if self.path != "/api/analyse":
            self._send(404, b"Not found", "text/plain")
            return
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_BODY:
            self._json({"error": "That message is too big."}, 413)
            return
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json({"error": "That was not valid JSON."}, 400)
            return
        self._json(analyse(lead_from_dict(data)))

    def log_message(self, format, *args):
        pass  # keep the terminal quiet


def main(port=8000):
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Lead Shield is running: open http://127.0.0.1:{port} in your browser. Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()

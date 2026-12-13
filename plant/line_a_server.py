"""Private, loopback-only browser preview: the shared-world dashboard at ``/``.

One world on one clock (plant.world_live over plant.shared_world): GET /api/world/meta,
SSE GET /api/world/stream, POST /api/world/control (start an explicit injection/response
pair, pause, resume, reset, speed). The module keeps its historical name so existing
launch commands still work; the standalone Line A and Tier 2 previews are retired (D-022).
Their old page bookmarks (``/line-a``, ``/index.html``, ``/tier2``) redirect to ``/``;
their old API paths answer 404.

Stdlib only. Serves plant/web/ and the simulated feed over SSE. It never binds a
non-loopback address, has no auth because it is never exposed, and has no write path:
the only POST endpoint drives the replay simulation (start/pause/resume/reset/speed).

    python3 -B -m plant.line_a_server            # http://127.0.0.1:8765/
    python3 -B -m plant.line_a_server --port 9000

For a remote review use an SSH tunnel (ssh -L 8765:127.0.0.1:8765 host); do not
change the bind address. Private VPS deployment needs its own go-ahead.

SSE stream: GET /api/world/stream (EventSource). Each ``world`` event's SSE id is
``<run_id>:<cursor>``; on reconnect the browser's Last-Event-ID resumes: ``snapshot``
up to that cursor, then each later event once, plus ``tick`` events with the run clock
and server-derived view. Unknown run or cursor gap -> one ``degraded`` event, then close.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import socket
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from plant import world_live as world_mod

WEB_DIR = Path(__file__).resolve().parent / "web"
STATIC = {"/": ("world.html", "text/html; charset=utf-8"),
          "/world.js": ("world.js", "text/javascript; charset=utf-8"),
          "/app.css": ("app.css", "text/css; charset=utf-8")}
# Bookmarks of the retired standalone previews (D-022): GET redirects to the shared world.
RETIRED_PAGES = frozenset({"/line-a", "/index.html", "/tier2"})
LOOPBACK = {"127.0.0.1": "127.0.0.1", "localhost": "127.0.0.1", "::1": "::1"}
ALLOWED_HOST_NAMES = {"127.0.0.1", "localhost", "[::1]"}
MAX_BODY = 4096
REQUEST_TIMEOUT_S = 30  # bounds idle reads and stalled writes per connection
EXPECTED_DISCONNECTS = (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; connect-src 'self'; img-src 'self' data:; "
                               "style-src 'self'; script-src 'self'; frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


def _wall() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


class _Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        # A client hanging up mid-request is expected (browser tab closed, test client
        # closed early); stay quiet for that only and report anything else as usual.
        if isinstance(sys.exc_info()[1], EXPECTED_DISCONNECTS):
            return
        super().handle_error(request, client_address)


class _Server6(_Server):
    address_family = socket.AF_INET6


def make_server(world: "world_mod.WorldSession | None" = None, *,
                host: str = "127.0.0.1", port: int = 8765, tick_s: float = 0.5) -> ThreadingHTTPServer:
    """Build (not start) the preview server. Refuses any non-loopback bind address."""
    if host not in LOOPBACK:
        raise ValueError(f"preview binds loopback only ({', '.join(sorted(LOOPBACK))}); got {host!r}")
    bind = LOOPBACK[host]

    class Handler(_Handler):
        pass

    Handler.world = world if world is not None else world_mod.WorldSession()
    Handler.tick_s = tick_s
    return (_Server6 if ":" in bind else _Server)((bind, port), Handler)


class _Handler(BaseHTTPRequestHandler):
    world: world_mod.WorldSession
    tick_s: float
    protocol_version = "HTTP/1.1"
    server_version = "FlowStatePreview/0.1"
    timeout = REQUEST_TIMEOUT_S

    def log_message(self, fmt, *args):  # keep test and terminal output quiet
        pass

    # ---- helpers
    def _host_ok(self) -> bool:
        host = (self.headers.get("Host") or "").strip()
        name = host.rsplit(":", 1)[0] if not host.startswith("[") else host.split("]")[0] + "]"
        return name in ALLOWED_HOST_NAMES

    def _send(self, status, body: bytes, ctype: str, close: bool = False):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        if close:  # e.g. a rejected request whose body was never read
            self.send_header("Connection", "close")
            self.close_connection = True
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, status, obj, close: bool = False):
        self._send(status, json.dumps(obj).encode("utf-8"), "application/json", close)

    def _redirect(self, location: str):
        self.send_response(HTTPStatus.MOVED_PERMANENTLY)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        self.end_headers()

    # ---- routes
    def do_GET(self):
        if not self._host_ok():
            return self._json(HTTPStatus.FORBIDDEN, {"error": "loopback host names only"})
        url = urlsplit(self.path)
        if url.path in STATIC:
            name, ctype = STATIC[url.path]
            return self._send(HTTPStatus.OK, (WEB_DIR / name).read_bytes(), ctype)
        if url.path in RETIRED_PAGES:
            return self._redirect("/")
        if url.path == "/api/world/meta":
            return self._json(HTTPStatus.OK, {"injections": world_mod.INJECTIONS, "responses": world_mod.RESPONSES,
                                              "pairs": [list(k) for k in world_mod.PAIRS],
                                              "speeds": list(world_mod.WorldSession.SPEEDS)})
        if url.path == "/api/world/stream":
            return self._world_stream()
        return self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})

    def do_POST(self):
        # Rejections below leave the body unread, so they close the connection rather
        # than let the body be parsed as the next keep-alive request.
        if not self._host_ok():
            return self._json(HTTPStatus.FORBIDDEN, {"error": "loopback host names only"}, close=True)
        path = urlsplit(self.path).path
        if path != "/api/world/control":
            return self._json(HTTPStatus.NOT_FOUND, {"error": "not found"}, close=True)
        if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
            return self._json(HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "application/json only"}, close=True)
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = -1
        if n < 0:
            return self._json(HTTPStatus.BAD_REQUEST, {"error": "bad Content-Length"}, close=True)
        if n > MAX_BODY:
            return self._json(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, {"error": "body too large"}, close=True)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
            action = body.get("action")
            run_id = self._world_control(action, body)
        except (ValueError, TypeError, AttributeError, json.JSONDecodeError) as exc:
            return self._json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
        return self._json(HTTPStatus.OK, {"run_id": run_id})

    def _world_control(self, action, body):
        w = self.world
        if action == "start":
            w.start(body.get("injection"), body.get("response"))
        elif action in ("pause", "resume", "reset"):
            getattr(w, action)()
        elif action == "speed":
            w.set_speed(body.get("speed"))
        else:
            raise ValueError(f"unknown action {action!r}; responses are scripted, there is no approval or write path")
        return w.run_id

    # ---- SSE
    def _frame(self, event, data, id_=None):
        out = f"event: {event}\n"
        if id_ is not None:
            out += f"id: {id_}\n"
        out += f"data: {json.dumps(data, separators=(',', ':'))}\n\n"
        self.wfile.write(out.encode("utf-8"))

    def _world_stream(self):
        """Shared-world feed: snapshot (events up to the cursor + view at the run clock), then each
        later event once as ``world`` (id <run_id>:<cursor>) and a ``tick`` with the clock and view."""
        run_id, cursor = None, None
        last = self.headers.get("Last-Event-ID") or ""
        if ":" in last:
            run_id, _, c = last.rpartition(":")
            try:
                cursor = int(c)
            except ValueError:
                cursor = -1
        self._sse_headers()
        w = self.world
        try:
            self.wfile.write(b"retry: 2000\n\n")
            try:
                snap = w.snapshot(run_id=run_id, cursor=cursor)
            except world_mod.ResumeError as exc:
                self._frame("degraded", {"reason": exc.reason, "detail": exc.detail,
                                         "current_run_id": w.run_id, "server_wall": _wall()})
                self.wfile.flush()
                return
            while True:
                cur_run, cur = snap["run"]["run_id"], snap["cursor"]
                self._frame("snapshot", snap, f"{cur_run}:{cur}")
                self.wfile.flush()
                while True:
                    run, events, tick = w.after(cur_run, cur)
                    if run != cur_run:
                        break
                    for e in events:
                        self._frame("world", e, f"{run}:{e['cursor']}")
                        cur = e["cursor"]
                    self._frame("tick", {**tick, "server_wall": _wall()})
                    self.wfile.flush()
                    with w.cond:
                        w.cond.wait(self.tick_s)
                snap = w.snapshot()  # a new run started: fresh snapshot from its current cursor
        except (*EXPECTED_DISCONNECTS, TimeoutError):
            return

    def _sse_headers(self):
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "close")
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        self.end_headers()
        self.close_connection = True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m plant.line_a_server",
                                 description="Private loopback preview: the shared-world dashboard.")
    ap.add_argument("--host", default="127.0.0.1", help="loopback only: 127.0.0.1, localhost or ::1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--speed", type=int, default=600, choices=world_mod.WorldSession.SPEEDS,
                    help="simulated seconds per wall-clock second")
    args = ap.parse_args(argv)
    try:
        httpd = make_server(world_mod.WorldSession(speed=args.speed), host=args.host, port=args.port)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    host, port = httpd.server_address[:2]
    print(f"FlowState shared-world preview (synthetic, simulation only) on http://{'[' + host + ']' if ':' in host else host}:{port}/  "
          "Ctrl-C to stop.", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Shared-world-only preview: retired standalone Line A / Tier 2 routes stay retired (D-022).

Rules under test
* ``/`` serves the shared-world dashboard and its assets; it has no nav to retired views.
* Old page bookmarks (``/line-a``, ``/index.html``, ``/tier2``, with or without a query)
  answer GET with ``301 Moved Permanently`` and ``Location: /`` exactly.
* Old API paths (``/api/state``, ``/api/meta``, ``/api/stream``, ``/api/tier2``,
  ``POST /api/control``) and the retired page scripts answer 404.
* The retired engine modules are gone from the tree; the server is one WorldSession.

Run from the repo root:
    python3 -B -m unittest plant.tests.test_preview_routes -v
"""

import http.client
import importlib.util
import json
import threading
import unittest
from pathlib import Path

from plant import line_a_server as srv
from plant import world_live as wl
from plant.tests.sse_helpers import FakeClock

WEB = Path(__file__).resolve().parents[1] / "web"
RETIRED_PAGES = ("/line-a", "/index.html", "/tier2", "/tier2?option=wait&as_of=09:30", "/line-a?x=1")
RETIRED_GET_APIS = ("/api/state", "/api/meta", "/api/stream", "/api/stream?run_id=r1&cursor=0",
                    "/api/tier2?option=wait&as_of=09:30", "/api/tier2", "/api/control")
RETIRED_ASSETS = ("/app.js", "/tier2.js", "/tier2.html")
RETIRED_MODULES = ("plant.line_a_live", "plant.line_a_replay", "plant.tier2_replay")


class RetiredRoutes(unittest.TestCase):
    def setUp(self):
        self.world = wl.WorldSession(clock=FakeClock(), speed=600)
        self.httpd = srv.make_server(world=self.world, host="127.0.0.1", port=0, tick_s=0.05)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(c.close)
        h = dict(headers or {})
        if body is not None:
            body, h["Content-Type"] = json.dumps(body), "application/json"
        c.request(method, path, body, h)
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()

    def test_old_page_bookmarks_redirect_to_root_exactly(self):
        for path in RETIRED_PAGES:
            status, headers, _ = self.req("GET", path)
            self.assertEqual(status, 301, path)
            self.assertEqual(headers.get("Location"), "/", path)
            self.assertEqual(headers.get("Cache-Control"), "no-store", path)

    def test_old_api_paths_404(self):
        for path in RETIRED_GET_APIS:
            status, headers, body = self.req("GET", path)
            self.assertEqual(status, 404, path)
            self.assertTrue(headers.get("Content-Type", "").startswith("application/json"), path)
            self.assertEqual(json.loads(body), {"error": "not found"}, path)
        for body in ({"action": "start", "path": "recovery"}, {"action": "reset"}):
            status, _, out = self.req("POST", "/api/control", body)
            self.assertEqual(status, 404, body)
            self.assertEqual(json.loads(out), {"error": "not found"})

    def test_old_page_assets_404(self):
        for path in RETIRED_ASSETS:
            self.assertEqual(self.req("GET", path)[0], 404, path)

    def test_root_and_world_routes_still_served(self):
        for path, ctype in (("/", "text/html"), ("/world.js", "text/javascript"), ("/app.css", "text/css"),
                            ("/api/world/meta", "application/json")):
            status, headers, _ = self.req("GET", path)
            self.assertEqual(status, 200, path)
            self.assertTrue(headers["Content-Type"].startswith(ctype), path)
        status, _, out = self.req("POST", "/api/world/control", {"action": "pause"})
        self.assertEqual((status, json.loads(out)["run_id"]), (200, self.world.run_id))

    def test_root_has_no_nav_to_retired_views(self):
        html = self.req("GET", "/")[2].decode()
        for banned in ('href="/line-a"', 'href="/tier2"', 'href="/index.html"', "Legacy", "regression"):
            self.assertNotIn(banned, html)
        js = (WEB / "world.js").read_text()
        for banned in ("/line-a", "/tier2", "/api/stream\"", "/api/control\"", "/api/state", "/api/meta\""):
            self.assertNotIn(banned, js)

    def test_redirect_and_404_keep_loopback_host_check(self):
        self.assertEqual(self.req("GET", "/line-a", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.req("GET", "/api/state", headers={"Host": "evil.example"})[0], 403)


class RetiredTree(unittest.TestCase):
    def test_retired_engines_and_assets_are_gone(self):
        for mod in RETIRED_MODULES:
            self.assertIsNone(importlib.util.find_spec(mod), mod)
        for name in ("index.html", "app.js", "tier2.html", "tier2.js"):
            self.assertFalse((WEB / name).exists(), name)
        self.assertTrue((WEB / "app.css").exists(), "app.css is the shared-world stylesheet")

    def test_server_is_one_world_session(self):
        self.assertFalse(hasattr(srv, "live") or hasattr(srv, "tier2"))
        httpd = srv.make_server(host="127.0.0.1", port=0)
        try:
            self.assertIsInstance(httpd.RequestHandlerClass.world, wl.WorldSession)
            self.assertFalse(hasattr(httpd.RequestHandlerClass, "session"))
        finally:
            httpd.server_close()

    def test_resume_error_lives_with_world_session(self):
        self.assertEqual(wl.ResumeError.__module__, "plant.world_live")
        e = wl.ResumeError("cursor_gap", "x")
        self.assertEqual((e.reason, e.detail, str(e)), ("cursor_gap", "x", "cursor_gap: x"))


if __name__ == "__main__":
    unittest.main()

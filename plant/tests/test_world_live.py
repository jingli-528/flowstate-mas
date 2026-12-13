"""Unified shared-world browser slice: plant.world_live (view + clock-paced session) and the
/ , /api/world/* routes on the loopback preview server.

Rules under test
* The browser view at ``as_of`` is built only from entities and events with t <= as_of:
  no later event id, no unbooked response load, no impact or deadline before its signal.
* One run clock paces one event feed; SSE ids are ``<run_id>:<cursor>`` over the backend's
  stable event ids; pause/reset/resume behave; Last-Event-ID resumes without duplicates.
* Controls pick an explicit (injection, response) pair; there is no approve/write action.
* ``/`` is the shared-world dashboard (retired standalone routes: test_preview_routes).

Run from the repo root:
    python3 -B -m unittest plant.tests.test_world_live -v
"""

import http.client
import json
import re
import shutil
import subprocess
import threading
import unittest
from pathlib import Path

from plant import shared_world as sw
from plant import world_live as wl
from plant.tests.sse_helpers import FakeClock, read_sse

WEB = Path(__file__).resolve().parents[1] / "web"


def view(path, t):
    return wl.view(sw.replay(path), t)


class Pairs(unittest.TestCase):
    def test_every_path_has_exactly_one_explicit_pair(self):
        self.assertEqual(sorted(wl.PAIRS.values()), sorted(sw.ALL_PATHS))
        self.assertEqual(wl.path_for("none", "no_action"), "normal")
        self.assertEqual(wl.path_for("trailer_delay", "no_action"), "trailer_delay")
        self.assertEqual(wl.path_for("tier2_hold", "express"), "tier2_express")
        for bad in (("line_a_outage", "express"), ("none", "regular"), ("tier2_hold", "approve"), ("x", "no_action"),
                    (None, None)):
            with self.assertRaises(ValueError, msg=bad):
                wl.path_for(*bad)


class View(unittest.TestCase):
    def test_no_future_leak_any_minute(self):
        for path in ("tier2_express", "trailer_delay", "line_a_outage"):
            r = sw.replay(path)
            for m in range(sw.to_min(r["start"]), sw.to_min(r["end"]) + 1, 5):
                t = sw.fmt(m)
                v = wl.view(r, t)
                blob = json.dumps(v)
                for e in r["events"]:
                    if e["t"] > t:
                        self.assertNotIn(e["id"], blob, (path, t))
                for lid, ld in r["entities"].items():
                    if ld.get("added_by") and ld["added_by"] not in blob:
                        self.assertNotIn(lid, blob, (path, t, "unbooked load leaked"))
                for ld in v["loads"]:
                    for st, at in ld["stages"].items():
                        self.assertLessEqual(at, t, (path, t, ld["id"], st))
                self.assertNotIn("outcome", v)

    def test_paths_identical_before_their_signal(self):
        for path, t in (("tier2_express", "09:09"), ("trailer_delay", "10:29"), ("line_a_outage", "11:59")):
            a, b = view(path, t), view("normal", t)
            a.pop("path"), b.pop("path")
            self.assertEqual(a, b, path)

    def test_both_lines_work_order_and_commitments(self):
        v = view("normal", "08:00")
        self.assertEqual([(l["id"], l["role"]) for l in v["lines"]],
                         [("LINE-A", "line"), ("LINE-B", "line"), ("PLANT-SOUTH", "sister")])
        wo = v["work_order"]
        self.assertEqual((wo["plan_qty"], wo["produced"], wo["remaining"], wo["product"]),
                         (120, 0, 120, "PREMIUM-MODULE"))
        sister = v["lines"][2]
        self.assertEqual((sister["on_hand"], sister["reserve"], sister["spare"]), (70, 40, 30))
        self.assertEqual(sister["commitments"][0]["id"], "OC-SOUTH-0931")
        self.assertEqual(sister["commitments"][0]["state"], "kept")
        self.assertEqual({s["id"] for s in v["suppliers"]}, {"SUP-T1-AIRCO", "SUP-T2-MOTORS", "SUP-ALT-VENTA"})
        self.assertEqual(view("normal", "15:00")["work_order"]["produced"], 120)

    def test_load_timeline_carries_provider_service_trailer(self):
        v = view("tier2_express", "12:10")
        loads = {l["id"]: l for l in v["loads"]}
        alt = loads["IN-ALT-0071"]
        self.assertEqual((alt["provider"], alt["service"], alt["level"], alt["trailer"]),
                         ("CAR-SWIFT", "SVC-EXP", "express", "VAN-S-0071"))
        self.assertEqual(alt["stages"], {"loaded": "10:20", "pickup": "10:20", "arrived": "11:35",
                                         "received": "11:45", "released": "12:00", "ready": "12:10"})
        self.assertEqual(loads["IN-PRI-0412"]["status"], "held")
        self.assertEqual(loads["OUT-0920"]["direction"], "outbound")
        self.assertNotIn("IN-ALT-0071", {l["id"] for l in view("tier2_express", "09:59")["loads"]})

    def test_runout_and_both_deadlines_only_once_known(self):
        before = view("tier2_wait", "09:44")
        self.assertIsNone(before["impact"])
        self.assertEqual(before["options"], [])
        self.assertEqual(before["deadlines"], {"no_stop": None, "delivery": None})
        v = view("tier2_wait", "09:45")
        self.assertEqual((v["impact"]["cause"], v["impact"]["runout_at"], v["impact"]["shortage"]),
                         ("tier2_hold", "12:30", 75))
        self.assertEqual(v["deadlines"], {"no_stop": {"at": "10:20", "option": "express"},
                                          "delivery": {"at": "10:30", "option": "express"}})

    def test_no_action_vs_regular_vs_express(self):
        opts = {o["option"]: o for o in view("tier2_wait", "09:45")["options"]}
        self.assertEqual(list(opts), ["no_action", "regular", "express", "sister_spare"])
        self.assertEqual((opts["no_action"]["on_time"], opts["no_action"]["short_qty"]), (False, 75))
        # Evaluated at decision time (09:45, the impact), from visible facts only.
        self.assertEqual((opts["regular"]["level"], opts["regular"]["usable_at"], opts["regular"]["stop_min"],
                          opts["regular"]["staged_at"], opts["regular"]["on_time"]),
                         ("regular", "13:45", 75, "16:35", False))
        self.assertEqual((opts["express"]["level"], opts["express"]["usable_at"], opts["express"]["stop_min"],
                          opts["express"]["staged_at"], opts["express"]["on_time"]),
                         ("express", "11:55", 0, "15:20", True))
        self.assertEqual(opts["express"]["deadlines"], {"no_stop": "10:20", "delivery": "10:30"})
        self.assertEqual(opts["no_action"]["deadlines"], {"no_stop": None, "delivery": None})
        self.assertEqual((opts["sister_spare"]["qty"], opts["sister_spare"]["commitments"]["OC-SOUTH-0931"]),
                         (30, "kept"))

    def test_ready_vs_cutoff(self):
        out = view("normal", "08:00")["outbound"]
        self.assertEqual((out["cutoff"], out["projected_ready"], out["ready_at"]), ("15:30", "15:20", None))
        self.assertEqual(view("normal", "15:20")["outbound"]["ready_at"], "15:20")
        late = view("trailer_delay", "10:30")["outbound"]
        self.assertEqual((late["projected_ready"], late["projected_on_time"]), ("16:05", False))
        self.assertEqual(view("tier2_regular", "15:30")["outbound"]["status"], "cutoff_missed")

    def test_line_b_card_and_explicit_work_orders(self):
        v = view("normal", "08:00")
        wos = {w["id"]: w for w in v["work_orders"]}
        self.assertEqual(sorted(wos), ["WO-A-001", "WO-B-001"])
        self.assertEqual((wos["WO-B-001"]["line"], wos["WO-B-001"]["plan_qty"], wos["WO-B-001"]["ships_on"],
                          wos["WO-B-001"]["cutoff"]), ("LINE-B", 90, "OUT-0944", "12:00"))
        self.assertEqual(v["work_order"], wos["WO-A-001"])
        self.assertEqual(v["work_order"]["ships_on"], v["outbound"]["id"])
        b = v["line_b"]
        self.assertEqual((b["line"]["id"], b["line"]["status"], b["line"]["usable_stock"], b["work_order"]["id"]),
                         ("LINE-B", "scheduled", 90, "WO-B-001"))
        self.assertEqual((b["outbound"]["id"], b["outbound"]["cutoff"], b["outbound"]["projected_ready"],
                          b["outbound"]["projected_on_time"], b["outbound"]["ready_at"]),
                         ("OUT-0944", "12:00", "11:50", True, None))
        mid = view("tier2_wait", "10:00")["line_b"]
        self.assertEqual((mid["line"]["status"], mid["line"]["produced"], mid["work_order"]["remaining"]),
                         ("running", 45, 45))
        done = view("line_a_outage", "12:00")["line_b"]
        self.assertEqual((done["line"]["status"], done["outbound"]["ready_at"], done["outbound"]["status"]),
                         ("complete", "11:50", "staged"))

    def test_forecast_separates_decision_projection_from_scripted_execution(self):
        before = view("tier2_express", "09:44")
        self.assertIsNone(before["options_basis"])
        v = view("tier2_express", "09:45")
        self.assertEqual(v["options_basis"], {"kind": "decision_time_projection", "approve_at": "09:45"})
        opts = {o["option"]: o for o in v["options"]}
        self.assertIsNone(opts["no_action"]["assumed_approval_at"])
        for name in ("regular", "express", "sister_spare"):
            self.assertEqual(opts[name]["assumed_approval_at"], "09:45", name)
        self.assertEqual(opts["express"]["usable_at"], "11:55")
        pre = view("tier2_express", "09:59")
        self.assertIsNone(pre["approval"])
        blob = json.dumps([pre["options"], pre["options_basis"], pre["impact"], pre["deadlines"]])
        self.assertNotIn("10:00", blob, "scripted execution time must not leak before it happens")
        self.assertNotIn("12:10", blob)
        a = view("tier2_express", "10:00")
        self.assertEqual(a["options_basis"]["approve_at"], "09:45", "decision-time rows stay as projected")
        ap = a["approval"]
        self.assertEqual((ap["executed_at"], ap["decision_projection_at"], ap["usable_at"], ap["projected"]["staged_at"]),
                         ("10:00", "09:45", "12:10", "15:20"))

    def test_line_a_repair_pair_and_no_leak_every_minute(self):
        self.assertEqual(wl.path_for("line_a_outage", "maintenance_repair"), "line_a_repair")
        with self.assertRaises(ValueError):
            wl.path_for("tier2_hold", "maintenance_repair")
        for path in ("line_a_repair", "line_a_outage"):
            r = sw.replay(path)
            for m in range(sw.to_min(r["start"]), sw.to_min(r["end"]) + 1):
                t = sw.fmt(m)
                v = wl.view(r, t)
                blob = json.dumps(v)
                for e in r["events"]:
                    if e["t"] > t:
                        self.assertNotIn(e["id"], blob, (path, t))
                if t < "12:10":
                    self.assertIsNone(v["approval"], (path, t))
                    self.assertNotIn("MWO-A-0001", blob, (path, t))
                    self.assertNotIn("12:45", blob, (path, t, "execution-time resume leaked"))
                    other = wl.view(sw.replay("line_a_outage" if path == "line_a_repair" else "line_a_repair"), t)
                    self.assertEqual({k: x for k, x in v.items() if k != "path"},
                                     {k: x for k, x in other.items() if k != "path"}, (path, t))
                self.assertNotIn("outcome", v)

    def test_line_a_repair_decision_approval_and_cutoff(self):
        opts = {o["option"]: o for o in view("line_a_repair", "12:00")["options"]}
        self.assertEqual(list(opts), ["no_action", "maintenance_repair"])
        rep = opts["maintenance_repair"]
        self.assertEqual((rep["kind"], rep["resume_at"], rep["assumed_approval_at"], rep["staged_at"], rep["on_time"],
                          rep["short_at_cutoff"], rep["qty"], rep["service"]),
                         ("line_repair", "12:35", "12:00", "15:55", False, 3, 0, None))
        self.assertEqual((opts["no_action"]["short_qty"], opts["no_action"]["short_at_cutoff"]), (90, 90))
        mid = view("line_a_repair", "12:20")
        ap = mid["approval"]
        self.assertEqual((ap["kind"], ap["option"], ap["executed_at"], ap["decision_projection_at"], ap["resume_at"],
                          ap["line"], ap["repair_min"], ap["verify_min"], ap["projected"]["staged_at"]),
                         ("line_repair", "maintenance_repair", "12:10", "12:00", "12:45", "LINE-A", 25, 10, "16:05"))
        self.assertEqual((mid["outbound"]["projected_ready"], mid["outbound"]["projected_on_time"]), ("16:05", False),
                         "the booked repair counts in the live projection once approved")
        self.assertEqual(view("line_a_outage", "12:20")["outbound"]["projected_ready"], None)
        self.assertEqual(mid["line_b"]["outbound"]["status"], "staged")
        cut = view("line_a_repair", "15:30")["outbound"]
        self.assertEqual((cut["status"], cut["short_at_cutoff"]), ("cutoff_missed", 8))
        self.assertEqual(view("line_a_repair", "16:05")["outbound"]["ready_at"], "16:05")

    def test_approval_shown_after_it_happens(self):
        self.assertIsNone(view("tier2_express", "09:59")["approval"])
        a = view("tier2_express", "10:00")["approval"]
        self.assertEqual((a["option"], a["simulation_only"], a["t"]), ("express", True, "10:00"))


class Session(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.s = wl.WorldSession(clock=self.clock, speed=600)  # 10 sim min per wall second

    def test_initial_is_frozen_normal(self):
        snap = self.s.snapshot()
        self.assertEqual((snap["run"]["path"], snap["run"]["status"], snap["run"]["as_of"]), ("normal", "ready", "08:00"))
        self.clock.advance(100)
        self.assertEqual(self.s.snapshot()["run"]["as_of"], "08:00")

    def test_clock_paces_feed_pause_resume_reset(self):
        self.s.start("tier2_hold", "express")
        r = sw.replay("tier2_express")
        self.clock.advance(10.5)  # 600x: 105 sim min -> 09:45
        snap = self.s.snapshot()
        self.assertEqual(snap["run"]["status"], "running")
        self.assertEqual(snap["run"]["as_of"], "09:45")
        self.assertEqual([e["id"] for e in snap["events"]], [e["id"] for e in r["events"] if e["t"] <= "09:45"])
        self.assertEqual(snap["cursor"], len(snap["events"]))
        self.s.pause()
        self.clock.advance(1000)
        self.assertEqual(self.s.snapshot()["run"]["status"], "paused")
        self.assertEqual(self.s.snapshot()["run"]["as_of"], "09:45")
        self.s.resume()
        self.clock.advance(1000)
        end = self.s.snapshot()
        self.assertEqual((end["run"]["status"], end["run"]["as_of"]), ("ended", "17:00"))
        self.assertEqual(len(end["events"]), len(r["events"]))
        old = end["run"]["run_id"]
        self.s.reset()
        snap = self.s.snapshot()
        self.assertNotEqual(snap["run"]["run_id"], old)
        self.assertEqual((snap["run"]["path"], snap["run"]["status"], snap["run"]["as_of"], snap["cursor"]),
                         ("tier2_express", "ready", "08:00", 1))

    def test_after_yields_each_event_once(self):
        self.s.start("none", "no_action")
        rid = self.s.run_id
        seen, cur = [], 0
        for _ in range(60):
            self.clock.advance(1)
            run, evs, tick = self.s.after(rid, cur)
            self.assertEqual(run, rid)
            seen += evs
            cur += len(evs)
            self.assertEqual(tick["run"]["run_id"], rid)
        self.assertEqual([e["id"] for e in seen], [e["id"] for e in sw.replay("normal")["events"]])
        self.assertEqual([e["cursor"] for e in seen], list(range(1, len(seen) + 1)))

    def test_resume_errors_and_controls_validate(self):
        with self.assertRaises(wl.ResumeError):
            self.s.snapshot(run_id="nope", cursor=0)
        with self.assertRaises(wl.ResumeError):
            self.s.snapshot(run_id=self.s.run_id, cursor=99)
        for bad in (("line_a_outage", "regular"), ("tier2_hold", "approve")):
            with self.assertRaises(ValueError):
                self.s.start(*bad)
        with self.assertRaises(ValueError):
            self.s.set_speed(7)


class Routes(unittest.TestCase):
    def setUp(self):
        from plant import line_a_server as srv
        self.clock = FakeClock()
        self.world = wl.WorldSession(clock=self.clock, speed=600)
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
        return r.status, r.getheader("Content-Type") or "", r.read()

    def control(self, body):
        status, _, out = self.req("POST", "/api/world/control", body)
        return status, json.loads(out)

    def test_root_is_shared_world_dashboard(self):
        status, ctype, html = self.req("GET", "/")
        html = html.decode()
        self.assertEqual(status, 200)
        self.assertTrue(ctype.startswith("text/html"))
        self.assertIn('src="/world.js"', html)
        self.assertIn('href="/app.css"', html)

    def test_world_js_is_safe_and_matches_page_ids(self):
        status, ctype, js = self.req("GET", "/world.js")
        self.assertEqual(status, 200)
        self.assertTrue(ctype.startswith("text/javascript"))
        js = js.decode()
        for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "http://",
                       "https://", "/api/control\"", "/api/tier2"):
            self.assertNotIn(banned, js)
        self.assertIn("/api/world/stream", js)
        html = (WEB / "world.html").read_text()
        for i in set(re.findall(r'\$\("([a-z0-9-]+)"\)', js)):
            self.assertIn(f'id="{i}"', html, i)

    def test_meta_lists_pairs_without_script_times(self):
        status, _, body = self.req("GET", "/api/world/meta")
        meta = json.loads(body)
        self.assertEqual(status, 200)
        self.assertEqual({tuple(p) for p in meta["pairs"]}, set(wl.PAIRS))
        self.assertNotRegex(json.dumps(meta["injections"]), r"\d\d:\d\d")
        self.assertNotRegex(json.dumps(meta["responses"]), r"\d\d:\d\d", "response labels must not pre-announce times")

    def test_stream_snapshot_events_and_resume(self):
        self.assertEqual(self.control({"action": "start", "injection": "tier2_hold", "response": "express"})[0], 200)
        rid = self.world.run_id
        self.clock.advance(63)  # 630 sim min: clock clamps at the 17:00 shift end
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(c.close)
        c.request("GET", "/api/world/stream", headers={"Last-Event-ID": f"{rid}:3"})
        r = c.getresponse()
        self.assertEqual(r.getheader("Content-Type"), "text/event-stream")
        total = len(sw.replay("tier2_express")["events"])
        frames = read_sse(r, lambda fs: any(f.get("event") == "tick" for f in fs))
        c.close()
        self.assertEqual((frames[0]["event"], frames[0]["data"]["cursor"]), ("snapshot", 3))
        self.assertEqual(len(frames[0]["data"]["events"]), 3)
        evs = [f for f in frames if f.get("event") == "world"]
        self.assertEqual([f["data"]["cursor"] for f in evs], list(range(4, total + 1)))
        self.assertEqual(evs[-1]["id"], f"{rid}:{total}")
        tick = [f for f in frames if f.get("event") == "tick"][-1]["data"]
        self.assertEqual((tick["run"]["as_of"], tick["view"]["outbound"]["ready_at"]), ("17:00", "15:20"))

    def test_stream_unknown_run_degrades(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(c.close)
        c.request("GET", "/api/world/stream", headers={"Last-Event-ID": "w9999-normal:1"})
        frames = read_sse(c.getresponse(), lambda fs: True)
        self.assertEqual((frames[0]["event"], frames[0]["data"]["reason"]), ("degraded", "unknown_run"))

    def test_controls_are_simulation_only_and_validated(self):
        for body in ({"action": "start", "injection": "none", "response": "no_action"},
                     {"action": "start", "injection": "line_a_outage", "response": "maintenance_repair"},
                     {"action": "pause"},
                     {"action": "resume"}, {"action": "speed", "speed": 1200}, {"action": "reset"}):
            self.assertEqual(self.control(body)[0], 200, body)
        for bad in ({"action": "approve"}, {"action": "write"}, {"action": "start", "injection": "line_a_outage",
                                                                   "response": "express"},
                    {"action": "speed", "speed": 7}, [1]):
            self.assertEqual(self.control(bad)[0], 400, bad)
        self.assertEqual(self.req("GET", "/api/world/meta", headers={"Host": "evil.example"})[0], 403)
        self.assertEqual(self.req("POST", "/api/world/control", {"action": "pause"},
                                  {"Host": "evil.example"})[0], 403)


NODE = shutil.which("node")


@unittest.skipUnless(NODE, "node is required for the browser-script tests")
class PageScript(unittest.TestCase):
    """world.js rendered in Node against real session frames (fake DOM, fake EventSource)."""

    def run_steps(self, steps):
        meta = {"injections": wl.INJECTIONS, "responses": wl.RESPONSES, "pairs": [list(k) for k in wl.PAIRS],
                "speeds": list(wl.WorldSession.SPEEDS)}
        p = subprocess.run([NODE, str(Path(__file__).with_name("world_web_harness.js")), str(WEB / "world.js")],
                           input=json.dumps({"meta": meta, "steps": steps}), capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def frames(self, injection, response, minutes):
        clock = FakeClock()
        s = wl.WorldSession(clock=clock, speed=60)  # 1 sim min per wall second
        s.start(injection, response)
        steps, cur, done = [], 0, 0
        for m in minutes:
            clock.advance(m - done)
            done = m
            if not steps:
                snap = s.snapshot()
                steps.append(["snapshot", snap])
                cur = snap["cursor"]
                continue
            _, evs, tick = s.after(s.run_id, cur)
            steps += [["world", e] for e in evs] + [["tick", tick]]
            cur += len(evs)
        return steps

    def test_every_pair_renders_through_the_shift(self):
        for inj, resp in wl.PAIRS:
            out = self.run_steps(self.frames(inj, resp, (0, 105, 130, 330, 540)))
            last = out[-1]
            self.assertEqual(last["as-of"], "17:00", (inj, resp))
            self.assertEqual(last["url"], "/api/world/stream")
            self.assertEqual(last["feed_rows"], len(sw.replay(wl.PAIRS[(inj, resp)])["events"]), (inj, resp))
            self.assertEqual((last["inj"], last["resp"]), (inj, resp))
            self.assertIn("120 PREMIUM-MODULE", last["wo-kv"])
            self.assertIn("PLANT-SOUTH", last["line-map"])

    def test_tier2_express_story_on_screen(self):
        out = self.run_steps(self.frames("tier2_hold", "express", (0, 104, 105, 120, 440)))
        early, staged = out[0], out[-1]
        self.assertEqual(early["impact-state"], "No impact known")
        self.assertIn("Not known yet", early["impact-kv"])
        self.assertIn("Projected 15:20", early["ready-state"])
        imp = next(o for o in out if o["as-of"] == "09:45")
        self.assertIn("12:30", imp["impact-kv"])
        self.assertIn("10:20 (express)", imp["impact-kv"])
        self.assertIn("10:30 (express)", imp["impact-kv"])
        for opt in ("No action", "regular", "express", "sister_spare"):
            self.assertIn(opt, imp["options-body"])
        self.assertNotIn("IN-ALT-0071", json.dumps(imp))
        appr = next(o for o in out if o["as-of"] == "10:00")
        self.assertIn("Scripted approval (simulation only) at 10:00: express", appr["approval"])
        self.assertIn("IN-ALT-0071", appr["loads-body"])
        self.assertIn("CAR-SWIFT", appr["loads-body"])
        self.assertIn("Ready 15:20 (on time)", staged["ready-state"])
        self.assertEqual(staged["disabled"], ["maintenance_repair"], "every Tier 2 response stays selectable")

    def test_line_b_card_and_forecast_labels_on_screen(self):
        out = self.run_steps(self.frames("tier2_hold", "express", (0, 105, 120, 230)))
        at = {o["as-of"]: o for o in out}  # last frame at each run-clock minute
        first, imp, appr, last = out[0], at["09:45"], at["10:00"], out[-1]
        self.assertEqual(last["as-of"], "11:50")
        self.assertIn("WO-B-001", first["wo-kv"])
        self.assertIn("OUT-0944", first["wo-kv"])
        self.assertIn("Projected 11:50 (before cutoff)", first["lineb-state"])
        self.assertIn("LINE-B", first["lineb-kv"])
        self.assertIn("12:00", first["lineb-kv"])
        self.assertIn("Ready 11:50 (on time)", last["lineb-state"])
        self.assertIn("No projection yet", first["options-basis"])
        self.assertIn("assume approval at 09:45", imp["options-basis"])
        self.assertNotIn("10:00", imp["options-basis"] + imp["approval"])
        self.assertIn("Executed 10:00", appr["approval"])
        self.assertIn("projected at 09:45", appr["approval"])
        page = (WEB / "world.html").read_text().lower() + (WEB / "world.js").read_text().lower()
        for word in ("shift", "8h", "8-hour", "staffed"):
            self.assertNotIn(word, page, word)

    def test_line_a_repair_story_on_screen(self):
        out = self.run_steps(self.frames("line_a_outage", "maintenance_repair", (0, 239, 240, 250, 450, 485, 540)))
        at = {o["as-of"]: o for o in out}
        self.assertEqual(sorted(out[0]["disabled"]), ["express", "regular", "sister_spare"])
        self.assertEqual(out[0]["resp"], "maintenance_repair")
        self.assertNotIn("maintenance_repair", at["11:59"]["options-body"])
        imp = at["12:00"]
        self.assertIn("maintenance_repair", imp["options-body"])
        self.assertIn("Resumes 12:35", imp["options-body"])
        self.assertIn("25 min repair + 10 min verification", imp["options-body"])
        self.assertIn("assume approval at 12:00", imp["options-basis"])
        self.assertEqual(imp["approval"], "No approval recorded.")
        appr = at["12:10"]["approval"]
        self.assertIn("Scripted approval (simulation only) at 12:10: maintenance_repair on LINE-A", appr)
        self.assertIn("synthetic", appr)
        self.assertIn("resume 12:45", appr)
        self.assertIn("ready 16:05 (after cutoff)", appr)
        self.assertIn("8 not built by cutoff", appr)
        self.assertIn("projected at 12:00", appr)
        self.assertIn("Cutoff missed: 8 unfinished", at["15:30"]["ready-state"])
        self.assertIn("Ready 16:05 (late)", at["16:05"]["ready-state"])
        self.assertIn("Ready 11:50 (on time)", at["17:00"]["lineb-state"])

    def test_response_choices_follow_injection(self):
        out = self.run_steps(self.frames("trailer_delay", "no_action", (0, 150)))
        self.assertEqual(sorted(out[-1]["disabled"]), ["express", "maintenance_repair", "regular", "sister_spare"])
        self.assertIn("Projected 16:05 (after cutoff)", out[-1]["ready-state"])
        self.assertIn("Only the no-action projection", out[-1]["options-body"])


if __name__ == "__main__":
    unittest.main()

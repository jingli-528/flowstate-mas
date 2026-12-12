"""Step 2a (PROJECT-PLAN 4e): live simulated UNS session over the Line A replay.

Focused tests for the replay-driven session: paused healthy 08:00 start,
availability-paced advancement on an injected monotonic clock, and the UNS
envelope (virtual-plant section 9) plus run_id and cursor.

Run from the repo root:
    python3 -B -m unittest plant.tests.test_line_a_live -v
"""

import http.client
import sys
import json
import threading
import unittest

from plant import line_a_live as live
from plant import line_a_replay as lar

ENVELOPE_FIELDS = {"event_id", "idempotency_key", "producer", "topic", "source_ts", "ingest_ts",
                   "seq", "quality", "schema", "payload", "run_id", "cursor"}


class FakeClock:
    """Monotonic seconds, advanced by the test."""

    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def advance(self, s):
        self.now += s


def sec(t):
    return lar.to_sec(t)


class PausedHealthyStart(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.s = live.ReplaySession(clock=self.clock, speed=60)

    def test_initial_state_is_paused_healthy_0800(self):
        snap = self.s.snapshot()
        p = snap["projection"]
        self.assertTrue(snap["run_id"])
        self.assertEqual(snap["cursor"], 0)
        self.assertEqual(p["run"]["status"], "initial")
        self.assertEqual(p["run"]["sim_time"], "08:00")
        self.assertIsNone(p["run"]["path"])
        self.assertEqual({c: v["state"] for c, v in p["cells"].items()},
                         {"CELL-A": "RUNNING", "CELL-B": "RUNNING"})
        self.assertEqual(p["order"]["qty"], 36)
        self.assertEqual(p["order"]["shipment"], "SHP-0920")
        self.assertEqual(p["order"]["cutoff"], "09:20")
        self.assertEqual(p["at_risk"]["slots"], [])
        self.assertIsNone(p["incident"])
        self.assertEqual(p["alerts"], [])
        self.assertEqual(snap["envelopes"], [])

    def test_clock_stays_frozen_before_start(self):
        self.clock.advance(3600)
        snap = self.s.snapshot()
        self.assertEqual(snap["projection"]["run"]["sim_time"], "08:00")
        self.assertEqual(snap["cursor"], 0)


class ReplayAdvancement(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.s = live.ReplaySession(clock=self.clock, speed=60)  # 1 sim min per wall s

    def test_start_creates_new_run_and_only_releases_available_events(self):
        before = self.s.snapshot()["run_id"]
        self.s.start("no_action")
        snap = self.s.snapshot()
        self.assertNotEqual(snap["run_id"], before)
        self.assertEqual(snap["projection"]["run"]["status"], "running")
        # At 08:00 the fault is available; the CMMS work order (t 08:03, ingest 08:08) is not.
        topics = [e["topic"] for e in snap["envelopes"]]
        self.assertIn("lss/port-alder/assembly/cell-a/state", topics)
        self.assertNotIn("lss/port-alder/cmms/workorder/WO-7781", topics)
        self.assertEqual(snap["projection"]["cells"]["CELL-A"]["state"], "DOWN")
        self.clock.advance(5)  # 08:05
        self.assertNotIn("lss/port-alder/cmms/workorder/WO-7781",
                         [e["topic"] for e in self.s.snapshot()["envelopes"]])
        self.clock.advance(3)  # 08:08
        snap = self.s.snapshot()
        self.assertEqual(snap["projection"]["run"]["sim_time"], "08:08")
        wo = [e for e in snap["envelopes"] if e["topic"].endswith("/cmms/workorder/WO-7781")]
        self.assertEqual(len(wo), 1)
        self.assertEqual((wo[0]["source_ts"], wo[0]["ingest_ts"]), ("08:03", "08:08"))
        for e in snap["envelopes"]:
            self.assertLessEqual(sec(e["ingest_ts"]), sec("08:08"))

    def test_envelope_contract_and_cursor_order(self):
        self.s.start("recovery")
        self.clock.advance(10_000)
        snap = self.s.snapshot()
        envs = snap["envelopes"]
        self.assertTrue(envs)
        self.assertEqual([e["cursor"] for e in envs], list(range(1, len(envs) + 1)))
        self.assertEqual(snap["cursor"], len(envs))
        keys = [(sec(e["ingest_ts"]), sec(e["source_ts"]), e["seq"]) for e in envs if e["seq"] is not None]
        self.assertEqual(keys, sorted(keys))
        ids = set()
        for e in envs:
            self.assertEqual(set(e) & ENVELOPE_FIELDS, ENVELOPE_FIELDS, e)
            self.assertEqual(e["run_id"], snap["run_id"])
            self.assertTrue(e["topic"].startswith("lss/port-alder/"))
            self.assertNotIn("/cmd", e["topic"])
            self.assertEqual(e["quality"], "GOOD")
            self.assertLessEqual(sec(e["source_ts"]), sec(e["ingest_ts"]))
            ids.add(e["event_id"])
        self.assertEqual(len(ids), len(envs), "event_id must be unique per run")


def run_to_end(path):
    clock = FakeClock()
    s = live.ReplaySession(clock=clock, speed=60)
    s.start(path)
    clock.advance(10_000)
    return s, s.snapshot()


class ReplayParity(unittest.TestCase):
    """Dashboard numbers equal the replay CLI's for the same run (PROJECT-PLAN 4e review checks)."""

    def assert_parity(self, path):
        spec = live.PATHS[path]
        expected = lar.replay(spec["run"], **spec["kwargs"])
        _, snap = run_to_end(path)
        envs = snap["envelopes"]
        self.assertEqual(snap["projection"]["run"]["status"], "complete")
        replay_envs = [e for e in envs if e["type"] != "outcome"]
        self.assertEqual(sorted(e["seq"] for e in replay_envs), sorted(e["seq"] for e in expected["events"]))
        by_seq = {e["seq"]: e for e in expected["events"]}
        for e in replay_envs:
            src = by_seq[e["seq"]]
            self.assertEqual((e["source_ts"], e["ingest_ts"], e["type"], e["payload"]),
                             (src["t"], src["ingest_t"], src["type"], src["payload"]))
        self.assertEqual(envs[-1]["type"], "outcome")
        self.assertEqual(envs[-1]["payload"], expected["outcome"])
        p = snap["projection"]
        self.assertEqual(p["readiness"]["actual_ready"], expected["outcome"]["ready"])
        self.assertEqual(p["readiness"]["slack_min"], expected["outcome"]["slack_min"])
        self.assertEqual(p["order"]["remaining"], len(expected["outcome"]["missing_slots"]))
        return p

    def test_no_fault(self):
        p = self.assert_parity("no_fault")
        self.assertNotIn("DOWN", {c["state"] for c in p["cells"].values()})
        self.assertIsNone(p["incident"])
        self.assertEqual(p["alerts"], [])
        self.assertEqual(p["order"]["released"], 36)
        self.assertEqual(p["readiness"]["status"], "ready_on_time")

    def test_no_action_is_a_miss_with_options_listed_not_chosen(self):
        p = self.assert_parity("no_action")
        self.assertEqual(p["at_risk"]["slots"], list(range(3, 37, 3)))
        self.assertEqual(p["cells"]["CELL-A"]["state"], "DOWN")
        self.assertEqual(p["readiness"]["status"], "missed")
        self.assertEqual(p["readiness"]["released_at_cutoff"], 24)
        self.assertEqual(p["incident"]["decision"], "deadline_passed")
        miss = next(a for a in p["alerts"] if a["id"] == "cutoff-miss")
        self.assertIn("12 not ready", miss["title"])
        self.assertTrue(miss["options"])
        self.assertTrue(all(o["status"] == "awaiting_human_decision" for o in miss["options"]))
        self.assertFalse(p["outcome"]["automatic_partial"])

    def test_recovery_0820(self):
        p = self.assert_parity("recovery")
        self.assertEqual((p["readiness"]["actual_ready"], p["readiness"]["slack_min"]), ("09:14", 6))
        self.assertEqual(p["readiness"]["status"], "ready_on_time")
        self.assertEqual(p["incident"]["decision"], "approved_scripted")
        self.assertTrue(p["incident"]["approval"]["scripted"])
        self.assertEqual(p["at_risk"]["open"], [])
        self.assertTrue(all(r["complete"] for r in p["racks"]))

    def test_recovery_plus_7(self):
        p = self.assert_parity("recovery_late")
        self.assertEqual(p["readiness"]["actual_ready"], "09:21")
        self.assertEqual(p["readiness"]["status"], "ready_late")
        miss = next(a for a in p["alerts"] if a["id"] == "cutoff-miss")
        self.assertIn("missed by 1 min", miss["title"])
        self.assertTrue(miss["options"])

    def test_repeat_run_gives_same_stream_apart_from_run_id(self):
        def strip(envs):
            return [{k: v for k, v in e.items() if k not in ("run_id", "event_id")} for e in envs]
        self.assertEqual(strip(run_to_end("recovery")[1]["envelopes"]),
                         strip(run_to_end("recovery")[1]["envelopes"]))


class Controls(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.s = live.ReplaySession(clock=self.clock, speed=60)

    def test_pause_freezes_and_resume_continues(self):
        self.s.start("recovery")
        self.clock.advance(10)  # 08:10
        self.s.pause()
        at = self.s.snapshot()
        self.clock.advance(600)
        still = self.s.snapshot()
        self.assertEqual(still["projection"]["run"]["status"], "paused")
        self.assertEqual(still["projection"]["run"]["sim_time"], "08:10")
        self.assertEqual(still["cursor"], at["cursor"])
        self.s.resume()
        self.clock.advance(5)
        self.assertEqual(self.s.snapshot()["projection"]["run"]["sim_time"], "08:15")

    def test_reset_returns_to_healthy_0800_under_new_run_id(self):
        old = self.s.start("no_action")
        self.clock.advance(30)
        new = self.s.reset()
        snap = self.s.snapshot()
        self.assertNotEqual(old, new)
        self.assertEqual(snap["projection"]["run"]["status"], "initial")
        self.assertEqual(snap["projection"]["cells"]["CELL-A"]["state"], "RUNNING")
        self.assertEqual(snap["cursor"], 0)
        # A client still on the old run gets the new run from cursor 0, never old messages.
        resumed = self.s.snapshot(run_id=old, cursor=12)
        self.assertTrue(resumed["superseded"])
        self.assertEqual((resumed["run_id"], resumed["cursor"]), (new, 0))
        self.assertEqual(self.s.after(old, 12)[1], [])

    def test_unknown_run_or_cursor_gap_cannot_resume(self):
        self.s.start("recovery")
        self.clock.advance(5)
        with self.assertRaises(live.ResumeError) as cm:
            self.s.snapshot(run_id="recovery-deadbeef", cursor=3)
        self.assertEqual(cm.exception.reason, "unknown_run")
        with self.assertRaises(live.ResumeError) as cm:
            self.s.snapshot(run_id=self.s.run_id, cursor=10_000)
        self.assertEqual(cm.exception.reason, "cursor_gap")

    def test_snapshot_then_resume_equals_uninterrupted_without_double_count(self):
        self.s.start("recovery")
        self.clock.advance(20)  # 08:20
        first = self.s.snapshot()
        k = first["cursor"] // 2
        resumed = self.s.snapshot(run_id=first["run_id"], cursor=k)
        self.assertEqual(resumed["envelopes"], first["envelopes"][:k])
        self.clock.advance(10_000)
        _, rest, final = self.s.after(first["run_id"], k)
        stitched = resumed["envelopes"] + rest
        full = self.s.snapshot()
        self.assertEqual([e["cursor"] for e in stitched], [e["cursor"] for e in full["envelopes"]])
        self.assertEqual(final["order"], full["projection"]["order"])
        # At-least-once redelivery of already-seen events must not change any count.
        run = full["projection"]["run"]
        dup = live.project(self.s._initial, stitched + first["envelopes"],
                           sim_now=sec(run["sim_time"]), run=run)
        for key in ("order", "racks", "cells", "at_risk", "readiness", "alerts"):
            self.assertEqual(dup[key], full["projection"][key], key)

    def test_withheld_topic_turns_stale_not_healthy(self):
        self.s.start("recovery")
        self.clock.advance(7)  # 08:07, Cell B RUNNING
        cell_b = "lss/port-alder/assembly/cell-b/state"
        self.assertEqual(self.s.snapshot()["projection"]["cells"]["CELL-B"]["freshness"], "fresh")
        self.s.withhold(cell_b)
        self.clock.advance(0.25)  # 15 sim s: at max_age_s, still fresh
        self.assertEqual(self.s.snapshot()["projection"]["cells"]["CELL-B"]["freshness"], "fresh")
        self.clock.advance(0.1)
        cb = self.s.snapshot()["projection"]["cells"]["CELL-B"]
        self.assertEqual(cb["freshness"], "stale")
        self.assertEqual(cb["display_state"], "STALE")
        self.s.withhold(cell_b, on=False)
        self.assertEqual(self.s.snapshot()["projection"]["cells"]["CELL-B"]["freshness"], "fresh")


# --------------------------------------------------------------------------- HTTP / SSE

def read_sse(resp, until):
    """Parse SSE frames from an http.client response until ``until(frames)`` is true."""
    frames, cur = [], {}
    while True:
        line = resp.fp.readline().decode("utf-8")
        if line == "":
            return frames
        line = line.rstrip("\n")
        if line == "":
            if "data" in cur:  # a block without data (e.g. retry only) dispatches no event
                cur["data"] = json.loads(cur["data"])
                frames.append(cur)
                cur = {}
                if until(frames):
                    return frames
            continue
        if line.startswith(":"):
            continue
        k, _, v = line.partition(":")
        cur[k] = v[1:] if v.startswith(" ") else v


class LoopbackServer(unittest.TestCase):
    def setUp(self):
        from plant import line_a_server as srv
        self.srv = srv
        self.clock = FakeClock()
        self.session = live.ReplaySession(clock=self.clock, speed=60)
        self.httpd = srv.make_server(self.session, host="127.0.0.1", port=0, tick_s=0.05)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def conn(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(c.close)
        return c

    def post(self, body):
        c = self.conn()
        c.request("POST", "/api/control", json.dumps(body), {"Content-Type": "application/json"})
        r = c.getresponse()
        out = r.status, json.loads(r.read() or b"{}")
        c.close()
        return out

    def stream(self, headers=None):
        c = self.conn()
        c.request("GET", "/api/stream", headers=headers or {})
        r = c.getresponse()
        self.assertEqual(r.status, 200)
        self.assertEqual(r.getheader("Content-Type"), "text/event-stream")
        return c, r

    def test_refuses_non_loopback_bind(self):
        for host in ("0.0.0.0", "::", "192.168.1.10", ""):
            with self.assertRaises(ValueError):
                self.srv.make_server(self.session, host=host, port=0)

    def test_rejects_foreign_host_header_and_non_json_post(self):
        c = self.conn()
        c.request("GET", "/api/state", headers={"Host": "evil.example:80"})
        self.assertEqual(c.getresponse().status, 403)
        c = self.conn()
        c.request("POST", "/api/control", "action=reset", {"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(c.getresponse().status, 415)

    def test_malformed_post_is_rejected_and_closed_without_server_errors(self):
        errors = []
        self.httpd.handle_error = lambda req, addr: errors.append(sys.exc_info()[1])
        cases = (({"Content-Type": "application/json", "Content-Length": "abc"}, b"", 400),
                 ({"Content-Type": "application/json", "Content-Length": str(self.srv.MAX_BODY + 1)}, b"", 413),
                 ({"Content-Type": "text/plain"}, b"action=reset", 415))
        for headers, body, want in cases:
            c = self.conn()
            c.putrequest("POST", "/api/control")
            for k, v in headers.items():
                c.putheader(k, v)
            c.endheaders(body)
            r = c.getresponse()
            self.assertEqual(r.status, want, headers)
            self.assertEqual(r.getheader("Connection"), "close")
            r.read()
            c.close()
        self.assertEqual(self.post([1, 2])[0], 400)  # valid JSON, wrong shape
        self.assertEqual(errors, [])

    def test_serves_static_ui_and_state(self):
        for path, ctype in (("/", "text/html"), ("/app.js", "text/javascript"), ("/app.css", "text/css")):
            c = self.conn()
            c.request("GET", path)
            r = c.getresponse()
            self.assertEqual(r.status, 200, path)
            self.assertTrue(r.getheader("Content-Type").startswith(ctype))
            r.read()
        c = self.conn()
        c.request("GET", "/../line_a_replay.py")
        self.assertEqual(c.getresponse().status, 404)
        c = self.conn()
        c.request("GET", "/api/state")
        state = json.loads(c.getresponse().read())
        self.assertEqual(state["projection"]["run"]["status"], "initial")

    def test_sse_snapshot_then_resume_from_last_event_id_without_duplicates(self):
        status, body = self.post({"action": "start", "path": "recovery"})
        self.assertEqual(status, 200)
        run_id = body["run_id"]
        self.clock.advance(20)  # 08:20
        c, r = self.stream()
        frames = read_sse(r, lambda fs: any(f.get("event") == "tick" for f in fs))
        c.close()
        self.assertEqual(frames[0]["event"], "snapshot")
        self.assertEqual(frames[0]["data"]["run_id"], run_id)
        self.assertEqual(frames[0]["id"], f"{run_id}:{frames[0]['data']['cursor']}")
        # Reconnect from a mid cursor: snapshot as of that cursor, then every later event once.
        mid = 4
        self.clock.advance(10_000)
        total = len(self.session.snapshot()["envelopes"])
        c, r = self.stream(headers={"Last-Event-ID": f"{run_id}:{mid}"})
        frames = read_sse(r, lambda fs: any(
            f.get("event") == "tick" and f["data"]["projection"]["run"]["cursor"] == total for f in fs))
        c.close()
        self.assertEqual(frames[0]["event"], "snapshot")
        self.assertEqual(frames[0]["data"]["cursor"], mid)
        uns = [f for f in frames if f.get("event") == "uns"]
        self.assertEqual([f["data"]["envelope"]["cursor"] for f in uns], list(range(mid + 1, total + 1)))
        self.assertEqual(uns[-1]["id"], f"{run_id}:{total}")
        self.assertIn("published_wall", uns[0]["data"])
        tick = [f for f in frames if f.get("event") == "tick"][-1]
        self.assertEqual(tick["data"]["projection"]["readiness"]["actual_ready"], "09:14")

    def test_sse_unknown_run_sends_degraded(self):
        self.post({"action": "start", "path": "recovery"})
        c, r = self.stream(headers={"Last-Event-ID": "recovery-00000000:3"})
        frames = read_sse(r, lambda fs: True)
        c.close()
        self.assertEqual(frames[0]["event"], "degraded")
        self.assertEqual(frames[0]["data"]["reason"], "unknown_run")

    def test_controls_are_simulation_only(self):
        self.assertEqual(self.post({"action": "start", "path": "no_fault"})[0], 200)
        self.assertEqual(self.post({"action": "pause"})[0], 200)
        self.assertEqual(self.post({"action": "resume"})[0], 200)
        self.assertEqual(self.post({"action": "speed", "speed": 120})[0], 200)
        self.assertEqual(self.post({"action": "withhold", "topic": "lss/port-alder/assembly/cell-b/state",
                                    "on": True})[0], 200)
        self.assertEqual(self.post({"action": "reset"})[0], 200)
        for bad in ({"action": "approve"}, {"action": "write"}, {"action": "start", "path": "S2"},
                    {"action": "speed", "speed": 7}):
            self.assertEqual(self.post(bad)[0], 400, bad)


if __name__ == "__main__":
    unittest.main()

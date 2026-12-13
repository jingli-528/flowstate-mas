"""Tier 2 point-in-time review: plant.tier2_replay.point_in_time and the /tier2 + /api/tier2
routes on the loopback preview server.

Point-in-time replay review, not live UNS: GET only, stateless, no writes, no network.
The key rule is no leakage: before the Tier 1 confirmation is ingested (09:15) the
response must not carry the impacted lot, ASN, shipment, shortage or any later result.
"""

import http.client
import json
import threading
import unittest
from unittest import mock

from plant import line_a_live as live
from plant import tier2_replay as t2

# Identifiers that only become known once the impact is confirmed (or later).
IMPACT_SECRETS = ("SHP-N-4410", "IN-LOT-2208", "ASN-T1-5521", "INC-T2-0001", "SHP-S-7302",
                  "PLANT-SOUTH", "ALT-SRC-EAST", "shortage")


def sec(t):
    return t2.to_sec(t)


def minutes(start="09:00", end="13:00"):
    return [t2.fmt(s) for s in range(sec(start), sec(end) + 1, 60)]


class PointInTime(unittest.TestCase):
    def test_0914_hides_unconfirmed_impact_and_every_future_result(self):
        for opt in t2.OPTIONS:
            v = t2.point_in_time(opt, "09:14")
            blob = json.dumps(v)
            for s in IMPACT_SECRETS:
                self.assertNotIn(s, blob, (opt, s))
            self.assertEqual(v["impact"], {"state": "unknown"})
            self.assertEqual([e["type"] for e in v["events"]], ["tier2_hold_notice"])
            for side in ("local", "donor"):
                self.assertEqual(v["commitments"][side], {"state": "unknown"}, (opt, side))
            for stage in ("received", "available"):
                self.assertEqual(v["stages"][stage], {"state": "unknown"}, (opt, stage))
            self.assertNotIn("outcome", v)
            self.assertNotIn("plan", v)

    def test_0915_impact_confirmed_with_evidence(self):
        v = t2.point_in_time("full_transfer", "09:15")
        imp = v["impact"]
        self.assertEqual(imp["state"], "confirmed")
        self.assertEqual((imp["shortage"], imp["shipment"], imp["inbound_lot"]), (8, "SHP-N-4410", "IN-LOT-2208"))
        self.assertEqual(len(imp["evidence_seqs"]), 2)
        self.assertEqual(v["commitments"]["local"]["state"], "pending")
        self.assertEqual(v["stages"]["received"], {"state": "pending"})
        self.assertNotIn("11:15", json.dumps(v))  # no future stage times leak

    def test_received_is_distinct_from_available(self):
        v = t2.point_in_time("full_transfer", "11:20")
        self.assertEqual(v["stages"]["received"], {"state": "done", "at": "11:15", "qty": 8})
        self.assertEqual(v["stages"]["available"], {"state": "pending"})
        self.assertNotIn("11:50", json.dumps(v))
        self.assertEqual(v["commitments"]["local"]["state"], "pending")

    def test_results_only_at_need_by(self):
        v = t2.point_in_time("full_transfer", "12:00")
        self.assertEqual(v["stages"]["available"], {"state": "done", "at": "11:50", "qty": 8})
        loc, don = v["commitments"]["local"], v["commitments"]["donor"]
        self.assertEqual((loc["state"], loc["short"]), ("met", 0))
        self.assertEqual((don["state"], don["short"], don["shipment"]), ("short", 4, "SHP-S-7302"))
        self.assertEqual(v["outcome"]["cost_usd"], 600)
        w = t2.point_in_time("wait", "12:00")
        self.assertEqual(w["commitments"]["local"]["state"], "short")
        self.assertEqual(w["stages"]["received"], {"state": "none"})

    def test_no_event_or_time_after_as_of_for_any_minute_or_option(self):
        for opt in t2.OPTIONS:
            full = t2.replay(opt)
            for as_of in minutes():
                v = t2.point_in_time(opt, as_of)
                cut = sec(as_of)
                self.assertEqual(v["events"], t2.view(full, as_of))
                for stage in v["stages"].values():
                    if "at" in stage:
                        self.assertLessEqual(sec(stage["at"]), cut)
                if cut < sec("09:15"):
                    self.assertEqual(v["impact"], {"state": "unknown"})
                if cut < sec("12:00"):
                    self.assertNotIn("outcome", v)
                    self.assertIn(v["commitments"]["local"]["state"], ("unknown", "pending"))

    def test_is_stateless_and_validates(self):
        self.assertEqual(t2.point_in_time("spare_transfer", "10:30"), t2.point_in_time("spare_transfer", "10:30"))
        for opt, as_of in (("nope", "09:14"), ("all", "09:14"), ("wait", "9:14"), ("wait", "25:00"),
                           ("wait", "08:59"), ("wait", "13:01"), ("wait", ""), ("wait", None),
                           ("wait", "09:14:00"), ("wait", " 09:14")):
            with self.assertRaises(ValueError, msg=(opt, as_of)):
                t2.point_in_time(opt, as_of)


def late_pickup_window(fx):
    """Transfer window 12:10-12:30: the approved pickup happens after the 12:00 need-by."""
    fx["pickup_windows"]["transfer"] = {"opens": "12:10", "closes": "12:30"}


def patched_fixture(mutate):
    real = t2._load_fixture

    def fake():
        fx = real()
        mutate(fx)
        return fx
    return mock.patch.object(t2, "_load_fixture", fake)


class PointInTimeKnownEventsOnly(unittest.TestCase):
    """Commitments and cost come from events known at as_of, never copied from the completed replay."""

    def test_late_pickup_full_replay_is_unchanged(self):
        with patched_fixture(late_pickup_window):
            r = t2.replay("full_transfer")
        o = r["outcome"]
        self.assertEqual(o["pickup"]["at"], "12:10")
        self.assertEqual((o["local"]["short"], o["donor"]["transferred"], o["cost"]["amount"]), (8, 8, 600))

    def test_need_by_before_pickup_shows_pending_and_no_charge(self):
        with patched_fixture(late_pickup_window):
            v = t2.point_in_time("full_transfer", "12:00")
        loc, don = v["commitments"]["local"], v["commitments"]["donor"]
        self.assertEqual((loc["state"], loc["short"], loc["available"]), ("short", 8, 4))
        self.assertEqual(don["state"], "pending")
        self.assertEqual((don["transferred"], don["remaining"]), (0, 12), "no donor stock subtracted before pickup")
        self.assertNotIn("short", don)
        self.assertEqual(v["outcome"]["cost_state"], "pending")
        self.assertIsNone(v["outcome"]["cost_usd"], "nothing charged before the pickup is observed")
        self.assertNotIn("600", json.dumps(v["outcome"]))
        self.assertEqual(v["stages"]["received"], {"state": "pending"})
        self.assertNotIn("pickup", [e["type"] for e in v["events"]])

    def test_observed_pickup_then_charges_and_subtracts(self):
        with patched_fixture(late_pickup_window):
            v = t2.point_in_time("full_transfer", "12:10")
        don = v["commitments"]["donor"]
        self.assertEqual((don["state"], don["transferred"], don["remaining"], don["short"]), ("short", 8, 4, 4))
        self.assertEqual(v["outcome"]["cost_usd"], 600)
        self.assertNotIn("cost_state", v["outcome"])

    def test_every_minute_cost_and_donor_follow_visible_pickup(self):
        with patched_fixture(late_pickup_window):
            for opt in ("full_transfer", "spare_transfer"):
                for as_of in minutes("12:00", "13:00"):
                    v = t2.point_in_time(opt, as_of)
                    picked = any(e["type"] == "pickup" for e in v["events"])
                    don = v["commitments"]["donor"]
                    self.assertEqual(don["transferred"] > 0, picked, (opt, as_of))
                    self.assertEqual(v["outcome"]["cost_usd"] is not None, picked, (opt, as_of))

    def test_shipped_fixture_point_in_time_unchanged_at_need_by(self):
        v = t2.point_in_time("full_transfer", "12:00")
        self.assertEqual(v["commitments"]["donor"]["state"], "short")
        self.assertEqual(v["outcome"], {"cost_usd": 600, "cost_note": "400 + 25 x 8",
                                        "cost_source": "synthetic rate card RC-SYN-TR-01 (tier2-supplier-hold.json)"})

    def test_as_of_must_be_exact_ascii(self):
        for bad in ("09:14\n", "09:14\r", "٠٩:١٤", "０９:１４", "\t09:14"):
            with self.assertRaises(ValueError, msg=repr(bad)):
                t2.point_in_time("wait", bad)


class Tier2Routes(unittest.TestCase):
    def setUp(self):
        from plant import line_a_server as srv
        self.srv = srv
        self.session = live.ReplaySession(speed=60)
        self.httpd = srv.make_server(self.session, host="127.0.0.1", port=0, tick_s=0.05)
        self.port = self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def get(self, path, headers=None, method="GET"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(c.close)
        c.request(method, path, headers=headers or {})
        r = c.getresponse()
        return r.status, r.getheader("Content-Type") or "", r.read()

    def api(self, query):
        status, ctype, body = self.get(f"/api/tier2?{query}")
        return status, json.loads(body)

    def test_serves_page_and_script_with_safe_labels(self):
        status, ctype, html = self.get("/tier2")
        self.assertEqual(status, 200)
        self.assertTrue(ctype.startswith("text/html"))
        html = html.decode()
        self.assertIn("Point-in-time replay review", html)
        self.assertIn('href="/app.css"', html)
        self.assertIn('src="/tier2.js"', html)
        status, ctype, js = self.get("/tier2.js")
        self.assertEqual(status, 200)
        self.assertTrue(ctype.startswith("text/javascript"))
        js = js.decode()
        self.assertIn("/api/tier2", js)
        for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "EventSource", "http://", "https://",
                       "/api/stream", "/api/control", "eval("):
            self.assertNotIn(banned, js)

    def test_line_a_page_links_to_tier2(self):
        status, _, html = self.get("/")
        self.assertEqual(status, 200)
        self.assertIn('href="/tier2"', html.decode())

    def test_api_0914_has_no_leak(self):
        for opt in t2.OPTIONS:
            status, v = self.api(f"option={opt}&as_of=09:14")
            self.assertEqual(status, 200)
            self.assertEqual(v, t2.point_in_time(opt, "09:14"))
            for s in IMPACT_SECRETS:
                self.assertNotIn(s, json.dumps(v))

    def test_api_matches_pure_function(self):
        status, v = self.api("option=express_replacement&as_of=12:00")
        self.assertEqual(status, 200)
        self.assertEqual(v, t2.point_in_time("express_replacement", "12:00"))
        self.assertEqual(v["mode"], "point_in_time_replay")

    def test_api_rejects_bad_or_extra_params(self):
        for q in ("", "option=wait", "as_of=09:14", "option=bogus&as_of=09:14", "option=wait&as_of=25:00",
                  "option=wait&as_of=08:00", "option=wait&as_of=09:14&approve_at=09:20",
                  "option=wait&option=full_transfer&as_of=09:14", "option=wait&as_of=09:14&as_of=12:00",
                  "option=wait&as_of=09%3A14%3A00", "option=wait&as_of=09:14%0A", "option=wait&as_of=09:14%0D%0A",
                  "option=wait&as_of=%D9%A0%D9%A9:%D9%A1%D9%A4"):
            status, v = self.api(q)
            self.assertEqual(status, 400, q)
            self.assertIn("error", v)

    def test_routes_are_narrow_get_only_and_host_checked(self):
        for path in ("/tier2/", "/tier2.html", "/api/tier2/x", "/tier2-supplier-hold.json", "/tier2_replay.py"):
            self.assertEqual(self.get(path)[0], 404, path)
        self.assertEqual(self.get("/api/tier2?option=wait&as_of=09:14", {"Host": "evil.example"})[0], 403)
        self.assertEqual(self.get("/tier2", {"Host": "evil.example"})[0], 403)
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        self.addCleanup(c.close)
        c.request("POST", "/api/tier2?option=wait&as_of=09:14", b"{}", {"Content-Type": "application/json"})
        self.assertEqual(c.getresponse().status, 404)

    def test_tier2_requests_do_not_touch_line_a_session(self):
        before = self.session.snapshot()
        for as_of in ("09:14", "10:00", "12:00"):
            self.assertEqual(self.api(f"option=full_transfer&as_of={as_of}")[0], 200)
        after = self.session.snapshot()
        self.assertEqual((before["run_id"], before["cursor"], before["projection"]["run"]["status"]),
                         (after["run_id"], after["cursor"], after["projection"]["run"]["status"]))


if __name__ == "__main__":
    unittest.main()

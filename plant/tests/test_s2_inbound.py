"""S2 replay: computed from inputs, compared with the fixture's stored answers.

    python3 -B -m unittest plant.tests.test_s2_inbound -v
"""

import copy
import unittest
from unittest import mock

from plant import s2_inbound as s2
from plant import shared_world as sw

RAW = sw._load_vp()["scenarios"][s2.SCENARIO]
m2 = sw.to_min


class Replay(unittest.TestCase):
    def test_delayed_matches_the_fixture_answers(self):
        o = s2.replay("s2_delayed")["outcome"]
        self.assertEqual((o["released_at"], o["needed_by"], o["short_by_min"]),
                         (RAW["wms_released_revised"], RAW["blowers_released_needed_by"],
                          RAW["released_stock_check"]["short_by_min"]))
        self.assertEqual((o["released_at"], o["needed_by"], o["short_by_min"]), ("11:10", "10:26", 44))
        self.assertEqual((o["ready_at"], o["slack_min"], o["cutoff_met"], o["built_by_cutoff"], o["unbuilt_at_cutoff"]),
                         ("12:04", -44, False, 0, 12))

    def test_on_time_meets_the_cutoff(self):
        r = s2.replay("s2_on_time")
        self.assertEqual((r["outcome"]["released_at"], r["outcome"]["cutoff_met"], r["outcome"]["short_by_min"]),
                         (RAW["wms_released_original"], True, 0))
        self.assertNotIn("carrier_message", [e["type"] for e in r["events"]])
        start = next(e["t"] for e in r["events"] if e["type"] == "line_started")
        self.assertEqual(start, RAW["run_start_latest"])

    def test_repeatable_ordered_and_arrival_is_not_stock(self):
        for p in s2.PATHS:
            r = s2.replay(p)
            self.assertEqual(r, s2.replay(p))
            times = [m2(e["t"]) for e in r["events"]]
            self.assertEqual(times, sorted(times))
            self.assertEqual(len({e["id"] for e in r["events"]}), len(r["events"]))
            usable = {e["type"]: e["payload"]["usable"] for e in r["events"] if "usable" in e["payload"]}
            self.assertEqual(usable, {"arrived": False, "receiving_step": False, "released_to_stock": True})
            self.assertEqual(r["writes"], [])

    def test_stored_answers_are_never_read(self):
        vp = sw._load_vp()
        for k in ("dock_to_stock_min", "wms_released_original", "wms_released_revised", "available_at_snapshot",
                  "run_start_latest", "blowers_released_needed_by", "naive_eta_check", "released_stock_check"):
            self.assertIn(k, vp["scenarios"][s2.SCENARIO])
            vp["scenarios"][s2.SCENARIO][k] = "WRONG"
        want = [s2.replay(p) for p in s2.PATHS]
        with mock.patch.object(sw, "_load_vp", lambda: copy.deepcopy(vp)):
            self.assertEqual([s2.replay(p) for p in s2.PATHS], want)

    def test_the_cutoff_turns_on_one_minute(self):
        vp = sw._load_vp()
        m = s2.model(s2.inputs(vp), {r["component"]: r for r in vp["inventory"]["records"]})
        self.assertTrue(s2.project(m, m2("09:56"))["cutoff_met"])  # 10:26 minus 30 min of receiving
        self.assertFalse(s2.project(m, m2("09:57"))["cutoff_met"])

    def test_unknown_path(self):
        with self.assertRaises(ValueError):
            s2.replay("s2_rescued")


if __name__ == "__main__":
    unittest.main()

"""Browser-script checks for plant/web/tier2.js, run in Node against a fake DOM.

The harness (tier2_web_harness.js) feeds real point_in_time views through a fetch it
controls, so these tests see the page while a request is pending, after it fails and
when replies arrive out of order. Rule under test: a view for one as-of time must
never stay on screen while another time is loading or after its load failed, and a
stale reply must never overwrite a newer one.

Run from the repo root:
    python3 -B -m unittest plant.tests.test_tier2_web -v
"""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

from plant import tier2_replay as t2

HERE = Path(__file__).resolve().parent
HARNESS = HERE / "tier2_web_harness.js"
SCRIPT = HERE.parent / "web" / "tier2.js"
NODE = shutil.which("node")

# Panels that show the replay projection (not the controls).
PROJECTION = ("as-of-big", "impact-state", "impact-kv", "c-local-state", "c-local", "c-donor-state", "c-donor",
              "plan-kv", "s-received-state", "s-received", "s-available-state", "s-available", "timeline")
PILLS = ("impact-state", "c-local-state", "c-donor-state", "s-received-state", "s-available-state")
# Facts first visible at 12:00 for full_transfer (or later than 09:30).
NOON_ONLY = ("11:50", "11:15", "SHP-S-7302", "600", "Met", "Short", "PLANT-SOUTH", "Done")


@unittest.skipUnless(NODE, "node is required for the browser-script tests")
class Tier2PageScript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        views = {t2.fmt(t2.to_sec("09:00") + m * 60): t2.point_in_time("full_transfer",
                                                                        t2.fmt(t2.to_sec("09:00") + m * 60))
                 for m in (0, 5, 14, 15, 180)}
        p = subprocess.run([NODE, str(HARNESS), str(SCRIPT)], input=json.dumps({"views": views}),
                           capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            raise AssertionError(f"harness failed: {p.stderr}")
        cls.steps = json.loads(p.stdout)

    def projection_text(self, step):
        s = self.steps[step]
        return " | ".join(s[i]["text"] for i in PROJECTION if s[i] is not None)

    def assert_no_noon_facts(self, step):
        text = self.projection_text(step)
        for token in NOON_ONLY:
            self.assertNotIn(token, text, f"{step}: stale 12:00 fact {token!r} still shown")

    def assert_pills_labelled(self, step):
        for pid in PILLS:
            self.assertTrue(self.steps[step][pid]["text"].strip(), f"{step}: {pid} lost its text label")

    def test_noon_view_renders_results(self):
        text = self.projection_text("at_noon")
        for token in ("SHP-S-7302", "600", "11:50", "Met", "Short"):
            self.assertIn(token, text)
        self.assertEqual(self.steps["at_noon"]["main"]["attrs"].get("aria-busy"), "false")

    def test_rewind_clears_projection_while_pending(self):
        s = self.steps["pending_rewind"]
        self.assert_no_noon_facts("pending_rewind")
        self.assert_pills_labelled("pending_rewind")
        self.assertEqual(s["as-of-out"]["text"], "09:14")
        self.assertIn("Loading", s["load"]["text"])
        self.assertEqual(s["main"]["attrs"].get("aria-busy"), "true")
        self.assertEqual(s["timeline"]["text"], "")

    def test_failed_load_keeps_projection_cleared(self):
        s = self.steps["failed_rewind"]
        self.assert_no_noon_facts("failed_rewind")
        self.assert_pills_labelled("failed_rewind")
        self.assertIn("Could not load", s["msg"]["text"])
        self.assertIn("network down", s["msg"]["text"])
        self.assertEqual(s["load"]["text"], "Error")
        self.assertEqual(s["main"]["attrs"].get("aria-busy"), "false")

    def test_http_error_clears_projection(self):
        s = self.steps["http_error"]
        self.assert_no_noon_facts("http_error")
        self.assertIn("bad as_of", s["msg"]["text"])
        self.assertEqual(s["load"]["text"], "Error")

    def test_stale_reply_does_not_overwrite_newer_view(self):
        s = self.steps["race"]
        self.assert_no_noon_facts("race")
        self.assertEqual(s["as-of-big"]["text"], "09:14")
        self.assertIn("09:14", s["load"]["text"])
        self.assertEqual(s["main"]["attrs"].get("aria-busy"), "false")

    def test_stale_failure_does_not_clobber_newer_view(self):
        s = self.steps["race_stale_failure"]
        self.assertEqual(s["msg"]["text"], "")
        self.assertIn("09:14", s["load"]["text"])
        self.assertIn("Tier 2 hold seen", s["impact-kv"]["text"])

    def test_pre_notice_is_labelled_as_no_notice_yet(self):
        pre, post = self.steps["pre_notice"], self.steps["post_notice"]
        self.assertEqual(pre["timeline"]["text"], "")
        self.assertNotIn("Tier 2 hold seen", pre["impact-kv"]["text"])
        self.assertIn("No Tier 2 supplier notice ingested yet", pre["impact-kv"]["text"])
        self.assertIn("No supplier notice yet", pre["impact-state"]["text"])
        self.assertIn("Tier 2 hold seen", post["impact-kv"]["text"])
        self.assertNotIn("No supplier notice", post["impact-state"]["text"])

    def test_no_requests_left_hanging(self):
        self.assertEqual(self.steps["unresolved"], 0)


if __name__ == "__main__":
    unittest.main()

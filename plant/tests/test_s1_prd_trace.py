"""Tests for the traces of the PRD's S1 (D-032): Cell A stops at 08:00, SHP-0920 is due 09:20.

The four runs are the virtual-plant S1 paths of ``plant.shared_world``. Forged traces are
renumbered and re-sealed with a valid digest, so only the meaning checks can catch them.

Run from the repo root:
    python3 -B -m unittest plant.tests.test_s1_prd_trace -v
"""

import contextlib
import copy
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from plant import s1_trace as st
from plant import shared_world as sw

RUNS = ("s1_normal", "s1_no_action", "s1_reroute", "s1_reroute_late")
# PRD Appendix C.1: (ready, slack, cutoff met, built, unbuilt, readiness, decision still open)
EXPECTED = {
    "s1_normal": ("08:40", 40, True, 36, 0, "staged", False),
    "s1_no_action": (None, None, False, 24, 12, "unbuilt", True),
    "s1_reroute": ("09:14", 6, True, 36, 0, "staged", False),
    "s1_reroute_late": ("09:21", -1, False, 36, 0, "staging_incomplete", True),
}
TEXT = {p: st.serialize(st.build_records(p)) for p in RUNS}


def recs(path):
    return [json.loads(x) for x in TEXT[path].splitlines()]


def one(records, **match):
    return next(r for r in records if all(r.get(k) == v for k, v in match.items()))


def forge(records):
    """Renumber and re-seal, as a careful forger would."""
    body = [r for r in records if r["kind"] != "run_end"]
    spans = {r["span_id"]: f"sp-{i:04d}" for i, r in enumerate(body)}
    for i, r in enumerate(body):
        r["seq"], r["span_id"] = i, f"sp-{i:04d}"
        if r["parent_span_id"] is not None:
            r["parent_span_id"] = spans.get(r["parent_span_id"], st.ROOT_SPAN)
    return st.serialize(body)


class ValidTraces(unittest.TestCase):
    def test_all_four_validate_and_repeat_identically(self):
        self.assertEqual(st.PRD_PATHS, RUNS)
        for p in RUNS:
            with self.subTest(path=p):
                self.assertEqual(st.validate_text(TEXT[p]), [])
                self.assertEqual(st.serialize(st.build_records(p)), TEXT[p])
                self.assertEqual(recs(p)[-1]["status"], "pass")
                self.assertEqual(recs(p)[-1]["writes"], 0)

    def test_outcomes_match_the_prd(self):
        for p in RUNS:
            o = one(recs(p), kind="outcome")
            with self.subTest(path=p):
                self.assertEqual((o["ready_at"], o["slack_min"], o["cutoff_met"], o["built_at_cutoff"],
                                  o["unbuilt_at_cutoff"], o["readiness_at_cutoff"], o["human_decision_open"]),
                                 EXPECTED[p])
                self.assertEqual((o["shipment"], o["qty"], o["dock_cutoff"]), ("SHP-0920", 36, "09:20"))

    def test_every_replay_event_recorded_unchanged(self):
        for p in RUNS:
            traced = [r for r in recs(p) if r["kind"] in ("event", "approval")]
            self.assertEqual([(r["event_id"], r["event_time"], r["source"], r["payload"]) for r in traced],
                             [(e["id"], e["t"], e["source"], e["payload"]) for e in sw.replay(p)["events"]])

    def test_identity(self):
        sha = hashlib.sha256(sw.VIRTUAL_PLANT_PATH.read_bytes()).hexdigest()
        for p in RUNS:
            self.assertEqual((recs(p)[0]["fixture_sha256"], recs(p)[0]["world"]), (sha, sw.VP_WORLD))
            self.assertEqual({r["trace_schema_version"] for r in recs(p)}, {"s1-trace/0.2.0"})
        self.assertEqual(len({recs(p)[0]["trace_id"] for p in RUNS}), 4)

    def test_recovery_steps_link_to_the_approval(self):
        for p, run in (("s1_reroute", "E0840-line_started-CELL-B"), ("s1_reroute_late", "E0847-line_started-CELL-B")):
            actions = [r for r in recs(p) if r["kind"] == "simulated_action"]
            self.assertEqual([a["effect_event_id"] for a in actions], ["E0820-kitting_started-RRT-SHP-0920", run])
            self.assertEqual({a["approval_id"] for a in actions}, {"E0820-approval-RRT-SHP-0920"})
            self.assertEqual({a["real_write"] for a in actions}, {False})
        for p in ("s1_normal", "s1_no_action"):
            self.assertFalse([r for r in recs(p) if r["kind"] in ("approval", "simulated_action")])

    def test_setback_is_unknown_at_approval_and_cited_later(self):
        r = recs("s1_reroute_late")
        self.assertEqual(one(r, kind="approval")["payload"]["projected"]["ready_at"], "09:14")
        late = one(r, event_id="E0840-impact_derived-SHP-0920")
        self.assertEqual(late["payload"]["projected"]["ready_at"], "09:21")
        self.assertEqual(late["evidence_ids"], ["E0840-setup_delay-CELL-B", "E0820-approval-RRT-SHP-0920"])

    def test_unbuilt_phases_are_skips(self):
        for p in RUNS:
            self.assertEqual({r["phase"] for r in recs(p) if r["kind"] == "skip"}, {"solver", "tools", "agent"})


class Forgeries(unittest.TestCase):
    def rejects(self, records, text):
        problems = st.validate_text(forge(records))
        self.assertTrue(any(text in x for x in problems), problems)

    def test_untouched_trace_survives_forge(self):
        for p in RUNS:
            self.assertEqual(st.validate_text(forge(recs(p))), [])

    def test_recovery_without_any_approval(self):
        r = [x for x in recs("s1_reroute") if x["kind"] not in ("approval", "simulated_action")]
        self.rejects(r, "recovery step must have exactly one action")

    def test_dropped_or_repeated_action(self):
        r = recs("s1_reroute")
        i = next(i for i, x in enumerate(r) if x["kind"] == "simulated_action")
        self.rejects(r[:i] + r[i + 1:], "recovery step must have exactly one action")
        self.rejects(r[:i + 1] + [copy.deepcopy(r[i])] + r[i + 1:], "recovery step must have exactly one action")

    def test_approval_of_a_plan_nobody_offered(self):
        r = recs("s1_reroute")
        one(r, kind="approval")["payload"]["moves"][0]["slots"] = [3, 6]
        self.rejects(r, "must cite an impact that offered this plan")

    def test_approval_of_an_infeasible_plan(self):
        r = recs("s1_reroute")
        one(r, event_type="impact_derived")["payload"]["options"]["reroute"]["feasible"] = False
        self.rejects(r, "must cite an impact that offered this plan")

    def test_running_other_slots_than_approved(self):
        r = recs("s1_reroute")
        one(r, event_id="E0840-line_started-CELL-B")["payload"]["slots"] = [3, 6]
        self.rejects(r, "does not name this order's earlier effect event")

    def test_real_write(self):
        r = recs("s1_reroute")
        one(r, kind="simulated_action")["real_write"] = True
        self.rejects(r, "real_write must be false")

    def test_claiming_the_late_shipment_was_on_time(self):
        r = recs("s1_reroute_late")
        one(r, kind="outcome").update(cutoff_met=True, readiness_at_cutoff="staged")
        self.rejects(r, "slack_min or cutoff_met disagrees")
        r = recs("s1_reroute_late")
        one(r, kind="outcome").update(ready_at="09:20", slack_min=0, cutoff_met=True, readiness_at_cutoff="staged")
        self.rejects(r, "ready_at must match and cite the staged event")

    def test_hiding_the_open_decision(self):
        for p in ("s1_no_action", "s1_reroute_late"):
            r = recs(p)
            one(r, kind="outcome")["human_decision_open"] = False
            self.rejects(r, "human_decision_open disagrees")

    def test_hiding_unbuilt_seats(self):
        r = recs("s1_no_action")
        one(r, kind="outcome").update(built_at_cutoff=36, unbuilt_at_cutoff=0, readiness_at_cutoff="staging_incomplete")
        self.rejects(r, "disagrees with its cited cutoff event")

    def test_evidence_from_the_future(self):
        r = recs("s1_reroute")
        a = one(r, kind="approval")
        a["evidence_ids"] = a["payload"]["evidence"] = ["E0914-staged-SHP-0920"]
        self.rejects(r, "was not previously available")

    def test_missing_outcome_and_delivery_claim(self):
        self.rejects([x for x in recs("s1_normal") if x["kind"] != "outcome"], "exactly one shipment outcome")
        r = recs("s1_normal")
        one(r, kind="outcome")["customer_delivery"] = "delivered"
        self.rejects(r, "customer_delivery must be")

    def test_undocumented_or_free_text_payload(self):
        r = recs("s1_reroute")
        one(r, event_type="line_down")["payload"]["cause"] = "Pat Doe said the line is down"
        self.rejects(r, "not a documented")
        r = recs("s1_reroute")
        one(r, event_type="impact_derived")["payload"]["options"]["reroute"]["moves"][0]["note"] = "x"
        self.rejects(r, "undocumented payload field")

    def test_schema_versions_do_not_mix(self):
        r = recs("s1_normal")
        for x in r:
            x["trace_schema_version"] = st.SCHEMA_VERSION
        self.rejects(r, "trace_schema_version is not s1-trace/0.2.0")

    def test_edit_without_reseal(self):
        self.assertIn("content digest mismatch: trace was modified after it was written",
                      st.validate_text(TEXT["s1_reroute"].replace('"qty":36', '"qty":35', 1)))


class ErrorsAndCli(unittest.TestCase):
    def test_replay_error_is_a_recorded_fail(self):
        with mock.patch.object(st.sw, "replay", side_effect=RuntimeError("Pat Doe, secret detail")):
            text = st.serialize(st.build_records("s1_reroute"))
        self.assertEqual(st.validate_text(text), [])
        self.assertEqual(json.loads(text.splitlines()[-1])["status"], "fail")
        self.assertNotIn("Pat", text)

    def test_cli_emits_and_validates(self):
        with tempfile.TemporaryDirectory() as d:
            files = [str(Path(d) / f"{p}.jsonl") for p in RUNS]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual([st.main(["emit", p, "--out", f]) for p, f in zip(RUNS, files)], [0] * 4)
                self.assertEqual(st.main(["validate", *files]), 0)
            self.assertEqual([Path(f).read_text(encoding="utf-8") for f in files], [TEXT[p] for p in RUNS])


if __name__ == "__main__":
    unittest.main()

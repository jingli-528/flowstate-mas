"""Contract tests for the read-only tools. A tool is open to callers only while these pass.

    python3 -B -m unittest core.tests.test_tools -v
"""

import copy
import json
import unittest
from pathlib import Path

from core import tools as tl
from evals.s1_cases import DOWN, _delay
from plant import shared_world as sw

SLOTS = list(range(3, 37, 3))
T = "08:00:20"


def reroute(order="after_planned", slots=SLOTS, **over):
    return tl.RecoveryOption("OPT", "reroute", ({"action": "reroute", "sku": "SKU-LH-PREM", "slots": list(slots),
                                                 "from": "CELL-A", "to": "CELL-B", "order": order, **over},))


def act(**a):
    return tl.RecoveryOption("OPT", "other", (a,))


def approved(opt, at):
    return {"event_id": "APR", "available_at": at, "type": "plan_approved", "subject": "P",
            "payload": {"option": opt.as_dict(), "approved_at": at}}


def codes(res):
    return [c["code"] for c in res.data["binding_constraints"]]


class Contract(unittest.TestCase):
    CALLS = (("get_shipment_status", {"shipment_id": "SHP-0920"}), ("trace_impact", {"event_id": "E1"}),
             ("verify_recovery_option", {"option": reroute()}),
             ("lookup_cost", {"category": "changeover_labor", "option": reroute()}),
             ("lookup_contract", {"clause_id": "C-3"}))

    def test_every_tool_shape_determinism_and_no_side_effects(self):
        self.assertEqual({n for n, _ in self.CALLS}, set(tl.CATALOG))
        for name, args in self.CALLS:
            with self.subTest(tool=name):
                p = tl.Plant([DOWN])
                before = json.dumps([p.vp, p.events, p.m["stock"]], sort_keys=True)
                a = tl.CATALOG[name](p, as_of=T, **args).as_dict()
                b = tl.CATALOG[name](p, as_of=T, **args).as_dict()
                self.assertEqual(a, b)
                self.assertEqual(json.dumps([p.vp, p.events, p.m["stock"]], sort_keys=True), before)
                self.assertEqual((a["tool"], a["status"], a["as_of"]), (name, "ok", T))
                self.assertTrue(a["evidence_ids"])
                self.assertEqual(a["freshness"], {"newest_record_at": "08:00", "stale": []})
                json.dumps(a)
                with self.assertRaises(ValueError):
                    tl.CATALOG[name](p, as_of="soon", **args)

    def test_missing_and_unknown_are_said_not_guessed(self):
        p = tl.Plant([DOWN])
        for r in (tl.get_shipment_status(p, "SHP-9", T), tl.trace_impact(p, "E9", T), tl.lookup_contract(p, "C-9", T)):
            self.assertEqual((r.status, r.data), ("missing", {}))
            self.assertTrue(r.reason)
        pen = tl.lookup_cost(p, "line_disruption_penalty", T)
        self.assertEqual((pen.status, pen.data["amount_usd"], pen.data["citation"]), ("unknown", "unknown", "C-5"))
        self.assertEqual(tl.lookup_cost(p, "overtime", T).data["amount_usd"], "unknown")

    def test_no_future_leakage(self):
        p = tl.Plant([{**DOWN, "available_at": "08:10"}, _delay("08:40")])
        self.assertEqual(tl.trace_impact(p, "E1", "08:09:59").status, "missing")
        self.assertEqual(tl.get_shipment_status(p, "SHP-0920", "08:09").data["down_cells"], [])
        self.assertEqual(tl.trace_impact(p, "E1", "08:10").status, "ok")
        for at, want in (("08:39:59", 0), ("08:40", 7)):
            self.assertEqual(tl.verify_recovery_option(p, reroute(), at).data["setup_overrun_min"], want)

    def test_answer_key_never_reaches_a_tool(self):
        """Corrupting every stored S1 answer changes nothing; changing an input does."""
        def results(vp):
            p = tl.Plant([DOWN], vp=vp)
            return [tl.CATALOG[n](p, as_of=T, **a).as_dict() for n, a in self.CALLS]
        vp = sw._load_vp()
        want = results(vp)
        bad = copy.deepcopy(vp)
        s1 = bad["scenarios"][tl.SCENARIO]
        for k in tl.ANSWER_KEYS:
            self.assertIn(k, s1)
            s1[k] = "WRONG"
        s1["kitting"].update(kitting_start_latest="WRONG", premium_kits_for_cell_b=-1)
        bad["commercial"]["s1_changeover_labor"].update(usd=-1, minutes=-1)
        for s in bad["sequence_slots"]:
            s.update(proposed_cell="WRONG", status_at_snapshot="WRONG")
        self.assertEqual(results(bad), want)
        seen = tl.Plant(vp=vp).vp["scenarios"][tl.SCENARIO]
        self.assertFalse(set(tl.ANSWER_KEYS) & set(seen))
        vp["scenarios"][tl.SCENARIO]["staging_min"] += 1
        self.assertNotEqual(results(vp), want)

    def test_core_never_reads_labels(self):
        for f in Path(tl.__file__).parent.glob("*.py"):
            src = f.read_text(encoding="utf-8")
            for word in ("golden-set", "hhh-questions", "import evals", "from evals"):
                self.assertNotIn(word, src, f.name)


class Checker(unittest.TestCase):
    def check(self, opt, as_of=T, events=(DOWN,), **kw):
        return tl.verify_recovery_option(tl.Plant(events, kw.pop("stock", None), kw.pop("vp", None)), opt, as_of, **kw)

    def test_matches_the_simulator_on_every_prd_path(self):
        opt = reroute()
        for path, events, built in (("s1_normal", [], 36), ("s1_no_action", [DOWN], 24),
                                    ("s1_reroute", [DOWN, approved(opt, "08:20")], 36),
                                    ("s1_reroute_late", [DOWN, approved(opt, "08:20"), _delay("08:40")], 36)):
            o, d = sw.replay(path)["outcome"], tl.get_shipment_status(tl.Plant(events), "SHP-0920", "09:20").data
            self.assertEqual((d["ready_at"], d["slack_min"], d["cutoff_met"], d["unbuilt_at_cutoff"], d["built_by_cutoff"]),
                             (o["outbound_ready_at"], o["slack_min"], o["on_time"], o["unbuilt_at_cutoff"], built), path)

    def test_deadlines_are_the_last_minutes_that_work(self):
        d = self.check(reroute()).data
        self.assertEqual((d["approval_deadline"], d["latest_on_time_approval"]), ("08:20", "08:26"))
        for at, ready, ok in (("08:20", "09:14", True), ("08:21", "09:15", True), ("08:26", "09:20", True),
                              ("08:27", "09:21", False)):
            r = self.check(reroute(), approve_at=at).data
            self.assertEqual((r["ready_at"], r["feasible"]), (ready, ok), at)

    def test_rejections_name_what_blocks(self):
        cases = ((reroute("before_planned"), "dock_cutoff"), (act(action="wait_for_cell", cell="CELL-A"), "restart_not_confirmed"),
                 (reroute(slots=SLOTS[:6]), "shipment_incomplete"), (reroute(slots=[1, 2]), "slots_do_not_match"),
                 (reroute(slots=SLOTS + [3]), "slot_used_twice"), (reroute(slots=[]), "slots_do_not_match"),
                 (reroute(to="CELL-Z"), "unknown_cell"), (reroute(to="CELL-A"), "cell_down"),
                 (reroute("whenever"), "unknown_order"), (act(action="buy_seats"), "unsupported_action"))
        for opt, code in cases:
            r = self.check(opt)
            self.assertIs(r.data["feasible"], False, code)
            self.assertIn(code, codes(r))
        self.assertIn("planned_run_already_started", codes(self.check(reroute("before_planned"), "08:10")))
        self.assertIn("source_cell_still_running", codes(self.check(reroute(), events=())))

    def test_forbidden_actions_are_never_feasible(self):
        for a in tl.FORBIDDEN_ACTIONS:
            opt = tl.RecoveryOption("X", "mixed", reroute().actions + ({"action": a},))
            r = self.check(opt)
            self.assertEqual((r.data["feasible"], codes(r)), (False, ["forbidden_action"]))

    def test_held_stock_does_not_count(self):
        vp = sw._load_vp()
        rec = next(r for r in vp["inventory"]["records"] if r["component"] == "CMP-BLOWER-VENT")
        rec.update(quarantine=5, available=11)  # still 16 on hand
        r = self.check(reroute(), vp=vp)
        self.assertEqual((r.data["feasible"], codes(r)), (False, ["material_short"]))

    def test_stale_stock_gives_no_verdict(self):
        r = self.check(reroute(), stock={"CMP-BLOWER-VENT": "07:58:00"})
        self.assertEqual((r.status, r.data["feasible"], r.freshness["stale"]), ("unknown", None, ["CMP-BLOWER-VENT"]))
        self.assertIsNone(r.data["ready_at"])
        self.assertIs(self.check(reroute(), stock={"CMP-BLOWER-VENT": "07:58:20"}).data["feasible"], True)  # exactly 120 s

    def test_approval_in_the_past_and_second_plan_are_refused(self):
        with self.assertRaises(ValueError):
            self.check(reroute(), "08:10", approve_at="08:05")
        other = reroute("before_planned")
        self.assertIn("another_plan_is_active", codes(self.check(other, "08:30", (DOWN, approved(reroute(), "08:20")))))


if __name__ == "__main__":
    unittest.main()

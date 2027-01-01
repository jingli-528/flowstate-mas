"""S1 reconciliation variants on the shared-world replay (D-023), after ``s1_reroute``.

Vertical slices, each RED before its GREEN:
  1. ``s1_reroute_late``: the same approved reroute, then a scripted +7 min on Cell B's
     BASE->PREM changeover (setup / first-off quality). Ready 09:21, a 1 min miss. At the
     09:20 cutoff every module is built (0 unbuilt) but staging is not finished: readiness is
     missing, not a shortfall. No automatic partial shipment and no departure is simulated.
  2. ``s1_normal`` (canonical, no fault) and ``s1_no_action`` (fault, nobody approves), and the
     before-authorization comparison against no action carried by impact and approval.

Numbers are derived from plant/virtual-plant.json inputs; the +7 min comes from the path script,
never from the fixture's S1 ``sensitivity`` answer key. Fixtures stay byte-identical.

Run from the repo root:
    python3 -B -m unittest plant.tests.test_s1_variants -v
"""

import contextlib
import copy
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import plant.shared_world as sw  # noqa: E402
from plant.tests.test_s1_reroute import ANSWER_KEY, VP, _TextStub, _hashes, _of  # noqa: E402

PREMIUM_SLOTS = list(range(3, 37, 3))


def _replay(path):
    try:
        return sw.replay(path), None
    except Exception as exc:  # RED until the path exists
        return None, exc


class _Base(unittest.TestCase):
    PATH = None

    @classmethod
    def setUpClass(cls):
        cls.sha = _hashes()
        cls.r, cls.err = _replay(cls.PATH)

    def setUp(self):
        if self.err is not None:
            self.fail(f"sw.replay({self.PATH!r}) not available yet: {type(self.err).__name__}: {self.err}")

    def tearDown(self):
        self.assertEqual(_hashes(), self.sha, "virtual-plant and shared-world fixtures must stay untouched")

    def shape(self, r):
        self.assertEqual(sw.replay(self.PATH), r, "deterministic")
        self.assertEqual((r["path"], r["synthetic"], r["writes"], r["start"]), (self.PATH, True, [], "08:00"))
        ev = r["events"]
        self.assertEqual(len({e["id"] for e in ev}), len(ev))
        self.assertEqual([sw.to_min(e["t"]) for e in ev], sorted(sw.to_min(e["t"]) for e in ev))
        for e in ev:
            self.assertIn(e["subject"], r["entities"], e["id"])
        self.assertEqual([e for e in ev if e["type"] in ("departed", "dispatched", "shipped", "line_up")], [],
                         "no departure and no Cell A restart are simulated")


class S1RerouteLate(_Base):
    PATH = "s1_reroute_late"

    def test_plus_7_min_misses_0920_by_one_minute_with_zero_unbuilt(self):
        r = self.r
        self.shape(r)
        self.assertNotIn("09:21", json.dumps(r["entities"]), "derived times are not inputs")

        # Same fault, impact and scripted, simulation-only approval as s1_reroute (D-004).
        (down,) = _of(r, "line_down", "CELL-A")
        imp0, imp1 = _of(r, "impact_derived")
        (appr,) = _of(r, "approval")
        self.assertEqual((down["t"], imp0["t"], appr["t"]), ("08:00", "08:00", "08:20"))
        self.assertEqual(imp0["payload"]["at_risk_slots"], PREMIUM_SLOTS)
        self.assertEqual((appr["source"], appr["payload"]["scripted"], appr["payload"]["simulation_only"],
                          appr["payload"]["writes"], appr["payload"]["evidence"]),
                         ("SCRIPTED_APPROVER", True, True, [], [imp0["id"]]))
        plan = r["entities"][appr["subject"]]
        self.assertEqual((plan["kind"], plan["simulation_only"], plan["writes"]), ("reroute_plan", True, []))
        # Decision-time visibility: at 08:20 the delay is not known yet, so the forecast is 09:14.
        self.assertEqual((appr["payload"]["projected"]["ready_at"], appr["payload"]["projected"]["on_time"]),
                         ("09:14", True))

        # 08:40: the BASE->PREM changeover should end; a scripted +7 min is reported instead.
        (delay,) = _of(r, "setup_delay", "CELL-B")
        self.assertEqual((delay["t"], delay["payload"]["to"], delay["payload"]["add_min"]), ("08:40", "PREM", 7))
        self.assertEqual(imp1["t"], "08:40")
        self.assertEqual(imp1["payload"]["evidence"], [delay["id"], appr["id"]])
        p = imp1["payload"]["projected"]
        self.assertEqual((p["ready_at"], p["on_time"], p["slack_min"], p["unbuilt_at_cutoff"],
                          p["automatic_partial_shipment"]), ("09:21", False, -1, 0, False))

        done = [e["t"] for e in _of(r, "changeover_done", "CELL-B")]
        prem = [e for e in _of(r, "line_started", "CELL-B") if e["payload"]["sku"] == "SKU-LH-PREM"]
        self.assertEqual(done, ["08:06", "08:47"])
        self.assertEqual([(e["t"], e["payload"]["routing"], e["payload"]["slots"]) for e in prem],
                         [("08:47", "RT-B-PREM", PREMIUM_SLOTS)])
        (stg,) = _of(r, "staging_started", "SHP-0920")
        (staged,) = _of(r, "staged", "SHP-0920")
        (cut,) = _of(r, "cutoff", "SHP-0920")
        self.assertEqual((stg["t"], staged["t"], cut["t"]), ("09:11", "09:21", "09:20"))

        # At the cutoff: all 36 built, 0 unbuilt, but not staged -> readiness missing, no fake shortfall.
        c = cut["payload"]
        self.assertEqual((c["staged"], c["qty"], c["built"], c["unbuilt_at_cutoff"], c["short_at_cutoff"],
                          c["readiness"], c["automatic_partial_shipment"], c["evidence"]),
                         (False, 36, 36, 0, 0, "staging_incomplete", False, [stg["id"]]))
        o = r["outcome"]
        self.assertEqual((o["outbound_ready_at"], o["on_time"], o["slack_min"], o["short_qty"],
                          o["unbuilt_at_cutoff"], o["readiness_at_cutoff"]),
                         ("09:21", False, -1, 0, 0, "staging_incomplete"))

    def test_late_numbers_come_from_inputs_and_script_not_sensitivity(self):
        base = json.loads(VP.read_text(encoding="utf-8"))
        scrambled = copy.deepcopy(base)
        s1 = scrambled["scenarios"]["S1_machine_down"]
        for k in ANSWER_KEY:
            s1[k] = None
        for slot in scrambled["sequence_slots"]:
            slot["proposed_cell"] = None
        with mock.patch.object(sw, "VIRTUAL_PLANT_PATH", _TextStub(scrambled)):
            self.assertEqual(sw.replay(self.PATH), self.r, "the S1 answer key must not be read")

        slower = copy.deepcopy(base)
        slower["changeovers"]["CELL-B"]["BASE->PREM"] = 12
        with mock.patch.object(sw, "VIRTUAL_PLANT_PATH", _TextStub(slower)):
            r = sw.replay(self.PATH)
        (delay,) = _of(r, "setup_delay", "CELL-B")
        (staged,) = _of(r, "staged", "SHP-0920")
        self.assertEqual((delay["t"], staged["t"], r["outcome"]["slack_min"]), ("08:42", "09:23", -3))


class S1NormalAndNoAction(unittest.TestCase):
    """Canonical no-fault day, the fault with nobody approving, and the comparison shown before
    authorization."""

    @classmethod
    def setUpClass(cls):
        cls.sha = _hashes()
        cls.r, cls.err = {}, None
        for p in ("s1_normal", "s1_no_action", "s1_reroute"):
            cls.r[p], err = _replay(p)
            cls.err = cls.err or err

    def setUp(self):
        if self.err is not None:
            self.fail(f"S1 normal/no-action paths not available yet: {type(self.err).__name__}: {self.err}")

    def tearDown(self):
        self.assertEqual(_hashes(), self.sha, "virtual-plant and shared-world fixtures must stay untouched")

    def test_canonical_no_fault_day_ships_on_time_without_any_decision(self):
        r = self.r["s1_normal"]
        self.assertEqual(sw.replay("s1_normal"), r)
        self.assertEqual((r["synthetic"], r["writes"]), (True, []))
        for t in ("line_down", "impact_derived", "approval", "kitting_started", "setup_delay"):
            self.assertEqual(_of(r, t), [], t)
        self.assertEqual([k for k, e in r["entities"].items() if e["kind"] == "reroute_plan"], [])
        a = _of(r, "line_started", "CELL-A")
        self.assertEqual([(e["t"], e["payload"]["routing"], e["payload"]["slots"]) for e in a],
                         [("08:00", "RT-A-PREM", PREMIUM_SLOTS)])
        self.assertEqual([e["t"] for e in _of(r, "line_completed", "CELL-A")], ["08:24"])
        self.assertEqual([e["t"] for e in _of(r, "line_completed", "CELL-B")], ["08:30"])
        (staged,) = _of(r, "staged", "SHP-0920")
        (cut,) = _of(r, "cutoff", "SHP-0920")
        self.assertEqual((staged["t"], cut["payload"]["staged"], cut["payload"]["built"],
                          cut["payload"]["readiness"]), ("08:40", True, 36, "staged"))
        o = r["outcome"]
        self.assertEqual((o["outbound_ready_at"], o["on_time"], o["slack_min"], o["short_qty"]),
                         ("08:40", True, 40, 0))
        # Every S1 path starts from the same canonical entities; approval only adds its plan.
        rer = {k: v for k, v in self.r["s1_reroute"]["entities"].items() if v["kind"] != "reroute_plan"}
        self.assertEqual(r["entities"], rer)

    def test_no_action_leaves_premium_unbuilt_a_real_shortfall(self):
        r = self.r["s1_no_action"]
        self.assertEqual((r["synthetic"], r["writes"]), (True, []))
        self.assertEqual(_of(r, "approval"), [])
        self.assertEqual(_of(r, "line_started", "CELL-A"), [], "Cell A stays down; its WIP and kits are not used")
        self.assertEqual(_of(r, "staging_started"), [], "no automatic partial shipment")
        (cut,) = _of(r, "cutoff", "SHP-0920")
        c = cut["payload"]
        self.assertEqual((c["staged"], c["built"], c["unbuilt_at_cutoff"], c["short_at_cutoff"], c["readiness"]),
                         (False, 24, 12, 12, "unbuilt"))
        o = r["outcome"]
        self.assertEqual((o["outbound_ready_at"], o["on_time"], o["short_qty"]), (None, False, 12))

    def test_impact_and_approval_compare_reroute_to_no_action_before_acting(self):
        (imp,) = _of(self.r["s1_reroute"], "impact_derived")
        (appr,) = _of(self.r["s1_reroute"], "approval")
        na = imp["payload"]["no_action"]
        cut = _of(self.r["s1_no_action"], "cutoff", "SHP-0920")[0]["payload"]
        self.assertEqual((na["on_time"], na["built_by_cutoff"], na["unbuilt_at_cutoff"], na["short_qty"]),
                         (False, cut["built"], cut["unbuilt_at_cutoff"], self.r["s1_no_action"]["outcome"]["short_qty"]))
        self.assertEqual(appr["payload"]["no_action"], na, "approval restates the no-action baseline it beats")
        opt = imp["payload"]["options"]["reroute"]
        self.assertEqual((opt["feasible"], opt["projected"]["ready_at"], opt["binding_component"],
                          opt["approval_deadlines"]["no_delay"]), (True, "09:14", "CMP-BLOWER-VENT", "08:20"))
        # Stock safety: released BOM from available stock only; held, reserved and Cell A WIP/kits excluded.
        blw = opt["components"]["CMP-BLOWER-VENT"]
        self.assertEqual((blw["need"], blw["available"], blw["remaining"], blw["held_excluded"]), (12, 12, 0, 4))
        self.assertEqual(opt["excluded_wip_and_kits"], ["KITS-A-PREM", "WIP-A-01", "WIP-A-02"])
        self.assertEqual([m["routing"] for m in opt["moves"]], ["RT-B-PREM"])

    def test_reroute_is_refused_when_released_stock_is_short(self):
        vp = json.loads(VP.read_text(encoding="utf-8"))
        rec = next(x for x in vp["inventory"]["records"] if x["component"] == "CMP-BLOWER-VENT")
        rec["available"], rec["quarantine"] = 8, 8  # 4 more blowers held: only 8 released
        with mock.patch.object(sw, "VIRTUAL_PLANT_PATH", _TextStub(vp)):
            r = sw.replay("s1_no_action")
            with self.assertRaisesRegex(ValueError, "not feasible"):
                sw.replay("s1_reroute")
        opt = _of(r, "impact_derived")[0]["payload"]["options"]["reroute"]
        self.assertEqual((opt["feasible"], opt["components"]["CMP-BLOWER-VENT"]["remaining"]), (False, -4))

    def test_cli_and_snapshot_serve_the_new_paths(self):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(sw.main(["s1_reroute", "--summary"]), 0)
        s = json.loads(buf.getvalue())
        self.assertEqual((s["path"], s["outcome"], s["approval"]["t"], s["approval"]["simulation_only"]),
                         ("s1_reroute", self.r["s1_reroute"]["outcome"], "08:20", True))
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(sw.main(["s1_reroute", "--as-of", "08:50"]), 0)
        snap = json.loads(buf.getvalue())
        self.assertEqual((snap["cells"]["CELL-A"]["status"], snap["cells"]["CELL-B"]["status"],
                          snap["shipment"]["built"], snap["shipment"]["status"]), ("down", "running", 29, "open"))
        early = sw.snapshot(self.r["s1_reroute"], "08:10")
        self.assertIsNone(early["approval"])
        self.assertNotIn("RRT-SHP-0920", early["entities"], "the plan is invisible before its approval")
        late = sw.snapshot(sw.replay("s1_reroute_late"), "09:20")
        self.assertEqual((late["shipment"]["built"], late["shipment"]["status"]), (36, "staging"))
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sw.main(["s1_normal", "--as-of", "07:59"]), 2)


def _vp():
    return json.loads(VP.read_text(encoding="utf-8"))


def _replay_with(vp, path):
    with mock.patch.object(sw, "VIRTUAL_PLANT_PATH", _TextStub(vp)):
        return sw.replay(path)


def _assert_evidence_in_past(tc, r):
    """Every cited event already happened: no event may cite a later one."""
    at = {e["id"]: sw.to_min(e["t"]) for e in r["events"]}
    for e in r["events"]:
        for cited in e["payload"].get("evidence", []):
            tc.assertIn(cited, at, e["id"])
            tc.assertLessEqual(at[cited], sw.to_min(e["t"]), f"{e['id']} cites future {cited}")


class S1ReviewBlockers(unittest.TestCase):
    """Four review blockers on the S1 reconciliation (RED first, then GREEN)."""

    def setUp(self):
        self.sha = _hashes()

    def tearDown(self):
        self.assertEqual(_hashes(), self.sha, "virtual-plant and shared-world fixtures must stay untouched")

    # (1) Setup for rerouted work is bound to the approval; production is bound to the kits.
    def _fast_cell_b(self):
        vp = _vp()
        next(r for r in vp["routings"] if r["id"] == "RT-B-BASE")["effective_cycle_s"] = 60
        vp["changeovers"]["CELL-B"]["BASE->PREM"] = 1
        return vp

    def test_reroute_setup_never_starts_before_the_approval(self):
        r = _replay_with(self._fast_cell_b(), "s1_reroute")
        (appr,) = _of(r, "approval")
        self.assertEqual(appr["t"], "08:20")
        self.assertEqual([e["t"] for e in _of(r, "line_completed", "CELL-B")][0], "08:18", "base ends early")
        prem_co = [e for e in _of(r, "changeover_started", "CELL-B") if e["payload"]["to"] == "PREM"]
        self.assertEqual([e["t"] for e in prem_co], ["08:20"], "BASE->PREM setup waits for the 08:20 approval")
        prem = [e for e in _of(r, "line_started", "CELL-B") if e["payload"]["sku"] == "SKU-LH-PREM"]
        self.assertEqual([e["t"] for e in prem], ["08:40"], "premium production waits for kits at 08:40")
        (kits,) = _of(r, "kits_ready")
        self.assertEqual(kits["t"], "08:40")
        self.assertEqual(r["outcome"]["outbound_ready_at"], "09:14")
        # Deadlines still hold: 08:20 is the latest approval that avoids delay, 08:26 the latest on time.
        self.assertEqual(appr["payload"]["approval_deadlines"], {"no_delay": "08:20", "delivery": "08:26"})
        (imp,) = _of(r, "impact_derived")
        self.assertEqual(imp["payload"]["options"]["reroute"]["approval_deadlines"],
                         {"no_delay": "08:00", "delivery": "08:26"})
        _assert_evidence_in_past(self, r)

    def test_late_impact_never_cites_a_future_approval(self):
        r = _replay_with(self._fast_cell_b(), "s1_reroute_late")
        (appr,) = _of(r, "approval")
        (delay,) = _of(r, "setup_delay", "CELL-B")
        self.assertGreaterEqual(sw.to_min(delay["t"]), sw.to_min(appr["t"]))
        self.assertEqual(delay["t"], "08:21", "the setup could only start at the 08:20 approval")
        _assert_evidence_in_past(self, r)
        for p in ("s1_reroute", "s1_reroute_late"):
            _assert_evidence_in_past(self, sw.replay(p))

    # (2) An infeasible option carries no forecast and no deadlines; approval still refuses it.
    def test_infeasible_reroute_has_no_forecast_or_deadlines(self):
        vp = _vp()
        rec = next(x for x in vp["inventory"]["records"] if x["component"] == "CMP-BLOWER-VENT")
        rec["available"], rec["quarantine"] = 8, 8
        r = _replay_with(vp, "s1_no_action")
        opt = _of(r, "impact_derived")[0]["payload"]["options"]["reroute"]
        self.assertFalse(opt["feasible"])
        self.assertIsNone(opt.get("projected"), "no forecast for an infeasible option")
        self.assertIsNone(opt.get("approval_deadlines"), "no deadlines for an infeasible option")
        with self.assertRaisesRegex(ValueError, "not feasible"):
            _replay_with(vp, "s1_reroute")

    # (3) Sequence, rack, load order and capacity come from the fixture, or it is rejected.
    def test_invalid_sequence_or_capacity_is_rejected_never_staged(self):
        def slot(vp, n):
            return next(s for s in vp["sequence_slots"] if s["slot"] == n)

        def dup_position(vp):
            slot(vp, 2)["position"] = 1

        def dup_slot(vp):
            slot(vp, 2)["slot"] = 1

        def missing_slot(vp):
            vp["sequence_slots"].remove(slot(vp, 36))

        def text_slot(vp):
            slot(vp, 5)["slot"] = "5"

        def bool_position(vp):
            slot(vp, 1)["position"] = True

        def position_out_of_rack(vp):
            slot(vp, 6)["position"] = 7

        def rack_not_loaded(vp):
            slot(vp, 1)["rack"] = "RK-107"

        def swapped_load_order(vp):
            o = vp["shipments"][0]["racks_in_load_order"]
            o[0], o[1] = o[1], o[0]

        def small_trailer(vp):
            vp["trailers"][0]["capacity_racks"] = 5

        def small_lane(vp):
            vp["dock_lanes"][0]["capacity_racks"] = 5

        def unknown_trailer(vp):
            vp["trailers"] = []

        cases = {dup_position: "rack position", dup_slot: "slot coverage", missing_slot: "slot coverage",
                 text_slot: "slot coverage", bool_position: "rack position", position_out_of_rack: "rack position",
                 rack_not_loaded: "load order", swapped_load_order: "load order", small_trailer: "capacity",
                 small_lane: "capacity", unknown_trailer: "trailer"}
        for mutate, msg in cases.items():
            for p in ("s1_normal", "s1_reroute"):
                with self.subTest(mutate.__name__, path=p):
                    vp = _vp()
                    mutate(vp)
                    with self.assertRaisesRegex(ValueError, msg):
                        _replay_with(vp, p)

    # (4) Documented 5-operator minimum (labor.per_cell_operators): no routing runs below it.
    def test_cell_b_premium_needs_the_documented_crew_minimum(self):
        base = _vp()
        self.assertEqual(base["labor"]["per_cell_operators"], 5)
        self.assertIsNotNone(sw._vp_routing(sw._vp_model(base), "SKU-LH-PREM", "CELL-B"))
        short_crew = copy.deepcopy(base)
        next(c for c in short_crew["cells"] if c["id"] == "CELL-B")["crew_operators"] = 4
        higher_min = copy.deepcopy(base)
        higher_min["labor"]["per_cell_operators"] = 6  # the minimum is read, not hard-coded
        for name, vp in (("crew 4 < 5", short_crew), ("crew 5 < 6", higher_min)):
            with self.subTest(name):
                self.assertIsNone(sw._vp_routing(sw._vp_model(vp), "SKU-LH-PREM", "CELL-B"))
                with self.assertRaisesRegex(ValueError, "operators"):
                    _replay_with(vp, "s1_reroute")
        no_labor = copy.deepcopy(base)
        del no_labor["labor"]["per_cell_operators"]
        with self.assertRaisesRegex(ValueError, "per_cell_operators"):
            _replay_with(no_labor, "s1_reroute")


class S1FinalReviewFindings(unittest.TestCase):
    """Final two review findings (RED first, then GREEN)."""

    def setUp(self):
        self.sha = _hashes()

    def tearDown(self):
        self.assertEqual(_hashes(), self.sha, "virtual-plant and shared-world fixtures must stay untouched")

    # (5) A family changeover takes a positive whole number of minutes. With 0 min BASE->PREM and a
    # fast base run, the setup delay would land in the approval's minute and sort before it.
    def test_non_positive_family_changeover_is_rejected_before_staging(self):
        for bad in (0, -1, 0.5, True, None):
            for p in ("s1_normal", "s1_reroute", "s1_reroute_late"):
                with self.subTest(minutes=bad, path=p):
                    vp = _vp()
                    next(r for r in vp["routings"] if r["id"] == "RT-B-BASE")["effective_cycle_s"] = 60
                    vp["changeovers"]["CELL-B"]["BASE->PREM"] = bad
                    with self.assertRaisesRegex(ValueError, r"changeover CELL-B BASE->PREM"):
                        _replay_with(vp, p)
        # 1 min is the documented minimum and still replays causally.
        vp = _vp()
        next(r for r in vp["routings"] if r["id"] == "RT-B-BASE")["effective_cycle_s"] = 60
        vp["changeovers"]["CELL-B"]["BASE->PREM"] = 1
        r = _replay_with(vp, "s1_reroute_late")
        order = [e["type"] for e in r["events"]]
        self.assertLess(order.index("approval"), order.index("setup_delay"))
        _assert_evidence_in_past(self, r)

    # (6) ``in_sequence`` is claimed only if the 866 order itself is in slot order.
    def test_swapped_or_broken_oem_sequence_is_rejected_never_staged(self):
        def slot(vp, n):
            return next(s for s in vp["sequence_slots"] if s["slot"] == n)

        def swapped(vp):
            a, b = slot(vp, 4), slot(vp, 5)
            a["oem_seq"], b["oem_seq"] = b["oem_seq"], a["oem_seq"]

        def gap(vp):
            slot(vp, 36)["oem_seq"] = "NRM-48338"

        def duplicate(vp):
            slot(vp, 36)["oem_seq"] = slot(vp, 35)["oem_seq"]

        def mixed_prefix(vp):
            slot(vp, 10)["oem_seq"] = "XYZ-48310"

        def missing(vp):
            del slot(vp, 7)["oem_seq"]

        def not_text(vp):
            slot(vp, 7)["oem_seq"] = 48307

        def no_number(vp):
            slot(vp, 7)["oem_seq"] = "NRM-ABCDE"

        def authoritative_swapped(vp):
            seq = [slot(vp, n)["oem_seq"] for n in range(1, 37)]
            seq[0], seq[1] = seq[1], seq[0]
            vp["shipments"][0]["oem_sequence"] = seq

        for mutate in (swapped, gap, duplicate, mixed_prefix, missing, not_text, no_number,
                       authoritative_swapped):
            for p in ("s1_normal", "s1_reroute"):
                with self.subTest(mutate.__name__, path=p):
                    vp = _vp()
                    mutate(vp)
                    with self.assertRaisesRegex(ValueError, "oem sequence"):
                        _replay_with(vp, p)

        # The rule is the format, not particular IDs: another consecutive run is accepted, and a
        # matching authoritative order is accepted.
        renumbered = _vp()
        for s in renumbered["sequence_slots"]:
            s["oem_seq"] = f"ABC-{70000 + s['slot']}"
        r = _replay_with(renumbered, "s1_reroute")
        (staged,) = _of(r, "staged", "SHP-0920")
        self.assertTrue(staged["payload"]["in_sequence"])
        listed = _vp()
        listed["shipments"][0]["oem_sequence"] = [slot(listed, n)["oem_seq"] for n in range(1, 37)]
        self.assertEqual(_replay_with(listed, "s1_reroute")["events"], sw.replay("s1_reroute")["events"])


if __name__ == "__main__":
    unittest.main()

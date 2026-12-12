"""RED tests for the proposed Line A (S1, Cell A down) replay: plant.line_a_replay.

Status: tests only. The module under test does not exist yet; every test here is
expected to fail until it is built. Approved scope: Line A simulation only
(Jing, Discord, 2026-12-12), per docs/virtual-plant.md sections 6 and 6a and
PROJECT-PLAN step 1 (AT-12 to AT-15, plus the S1 numbers in AT-05 and AT-07).

Minimal scope
-------------
In:  one deterministic, stdlib-only replay of S1 on the 2-cell, 3-SKU fixture,
     starting from a healthy 08:00 state with the clock paused; three runs
     (no_fault, recovery, no_action) plus a +7 min sensitivity branch of
     recovery; rule-based impact derivation from the raw OT fault; an explicit
     human approval at 08:20 gating every write; (t, seq) event order and an
     as-of view that honours ingest time.
Out: S2/S3/S4 or any other scenario, UI, server, broker/MQTT, agents, LLMs,
     solver, costing, and any change to plant/virtual-plant.json. The fixture is
     read-only; its S1 statuses and timeline are the answer key, never input.

Expected interface (proposed, compact)
--------------------------------------
    from plant import line_a_replay as lar

    lar.initial_state() -> dict
        Healthy, paused 08:00 state derived from the fixture with the answer
        key stripped. Keys: clock ("08:00"), paused (True), incidents ([]),
        writes ([]), cells {cell_id: {"state": ...}}, slots [{slot, oem_seq,
        sku, rack, position, status, serial, cell}], order {shipment, version,
        qty, oem_seq: [...]}, dock_cutoff_template {lane, cutoff},
        inventory {component: {on_hand, quarantine, reserved, available, hold}}.

    lar.derive_impact(state, event) -> dict | None
        Pure, deterministic rules: OT "DOWN" on a cell -> MES slots routed to
        that cell and not yet released -> confirmed order -> WMS racks and
        shipment. Returns {cell, shipment, slots, racks, complete_racks,
        record_refs} or None when the event is not a cell fault.

    lar.replay(run, *, approve_at=None, extra_delay_min=0) -> dict
        run in {"no_fault", "recovery", "no_action"}. approve_at ("HH:MM") is
        required for recovery and forbidden otherwise; it must fall in
        [08:00, approval deadline]. Returns {run, started_by, initial_state,
        events, incident, approval, writes, outcome, inventory}.
        events: [{t, seq, ingest_t, type, source, ...}] sorted by (t, seq).
        outcome: {cutoff, ready, slack_min, missing_slots, full_on_time,
        automatic_partial, human_options}.

    lar.view(result, as_of) -> list
        Events with t <= as_of and ingest_t <= as_of (no future leakage).

    CLI: python3 -m plant.line_a_replay RUN [--approve-at HH:MM]
         [--extra-delay-min N]  -> prints replay(...) as JSON on stdout.

Run from the repo root:
    python3 -B -m unittest plant.tests.test_line_a_replay -v
"""

import copy
import hashlib
import importlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "plant" / "virtual-plant.json"
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

try:
    lar = importlib.import_module("plant.line_a_replay")
    IMPORT_ERROR = None
except ImportError as exc:  # RED: expected until the module is built
    lar = None
    IMPORT_ERROR = exc


def to_sec(t):
    parts = [int(x) for x in t.split(":")]
    return parts[0] * 3600 + parts[1] * 60 + (parts[2] if len(parts) > 2 else 0)


def fixture_hash():
    return hashlib.sha256(FIXTURE.read_bytes()).hexdigest()


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_sha = fixture_hash()
        cls.p = json.loads(FIXTURE.read_text(encoding="utf-8"))
        cls.s1 = cls.p["scenarios"]["S1_machine_down"]  # answer key only
        cls.prem_slots = [s["slot"] for s in cls.p["sequence_slots"] if s["sku"] == "SKU-LH-PREM"]
        cls.base_slots = [s["slot"] for s in cls.p["sequence_slots"] if s["sku"] == "SKU-LH-BASE"]
        cls.shp = cls.p["shipments"][0]
        cls.held_ids = {r["hold"] for r in cls.p["inventory"]["records"] if r.get("hold")}
        cls.held_ids |= {w["hold"] for w in cls.p["wip"] if w["hold"]}
        cls.cell_a_topic = next(
            m["uns_topic"].rsplit("/op40", 1)[0] + "/state"
            for m in cls.p["id_map"] if m["cell"] == "CELL-A"
        )

    def setUp(self):
        if lar is None:
            self.fail(f"plant.line_a_replay not implemented yet ({IMPORT_ERROR})")

    def tearDown(self):
        self.assertEqual(fixture_hash(), self.fixture_sha, "fixture must stay read-only")

    def raw_fault(self, cell="CELL-A", topic=None):
        """Raw OT event only: no slot, shipment or risk information in it."""
        return {
            "t": "08:00", "seq": 1, "ingest_t": "08:00", "type": "ot_state",
            "source": "PLC-A" if cell == "CELL-A" else "PLC-B",
            "topic": topic or self.cell_a_topic,
            "payload": {"cell": cell, "state": "DOWN", "reason": "OP40_NUTRUNNER_FAULT"},
        }

    def recovery(self, **kw):
        return lar.replay("recovery", approve_at="08:20", **kw)


class TestHealthyPausedStart(Base):
    def test_paused_at_0800_with_no_incident(self):
        st = lar.initial_state()
        self.assertEqual(st["clock"], "08:00")
        self.assertIs(st["paused"], True)
        self.assertEqual(st["incidents"], [])
        self.assertEqual(st["writes"], [])
        self.assertEqual(st["cells"]["CELL-A"]["state"], "RUNNING")
        self.assertNotIn("DOWN", {c["state"] for c in st["cells"].values()})

    def test_premium_is_scheduled_on_cell_a_not_blocked(self):
        slots = {s["slot"]: s for s in lar.initial_state()["slots"]}
        self.assertEqual(len(slots), 36)
        for n in self.prem_slots:
            self.assertEqual(slots[n]["cell"], "CELL-A")
            self.assertEqual(slots[n]["status"], "SCHEDULED")

    def test_no_leaked_fixture_answer(self):
        dump = json.dumps(lar.initial_state(), sort_keys=True)
        for token in ("BLOCKED", "proposed", "DOWN", "risk", "09:14", "WO-7781",
                      "S1-", "slack", "approval_deadline", "binding"):
            self.assertNotIn(token, dump, f"answer-key token {token!r} leaked into 08:00 state")

    def test_order_and_cutoff_template_are_separate_records(self):
        st = lar.initial_state()
        self.assertEqual(st["dock_cutoff_template"], {"lane": "DL-1", "cutoff": "09:20"})
        order = st["order"]
        self.assertEqual((order["shipment"], order["qty"]), ("SHP-0920", 36))
        self.assertEqual(order["oem_seq"], [s["oem_seq"] for s in self.p["sequence_slots"]])
        self.assertNotIn("cutoff", order)

    def test_initial_state_is_a_fresh_copy(self):
        a = lar.initial_state()
        a["slots"].clear()
        self.assertEqual(len(lar.initial_state()["slots"]), 36)


class TestImpactDerivedFromRawFault(Base):
    def test_cell_a_fault_hits_12_premium_slots_and_all_6_racks(self):
        imp = lar.derive_impact(lar.initial_state(), self.raw_fault())
        self.assertEqual(imp["cell"], "CELL-A")
        self.assertEqual(imp["shipment"], "SHP-0920")
        self.assertEqual(imp["slots"], self.prem_slots)
        self.assertEqual(imp["slots"], self.s1["proposed_allocation"]["slots"])
        self.assertEqual(imp["racks"], self.shp["racks_in_load_order"])
        self.assertEqual(imp["complete_racks"], 0)

    def test_impact_cites_mes_edi_wms_evidence(self):
        imp = lar.derive_impact(lar.initial_state(), self.raw_fault())
        systems = {ref.split(":", 1)[0] for ref in imp["record_refs"]}
        self.assertTrue({"OT", "MES", "EDI", "WMS"} <= systems, imp["record_refs"])

    def test_impact_follows_routing_not_a_hardcoded_list(self):
        st = lar.initial_state()
        moved = copy.deepcopy(st)
        next(s for s in moved["slots"] if s["slot"] == 2)["cell"] = "CELL-A"
        self.assertEqual(lar.derive_impact(moved, self.raw_fault())["slots"],
                         sorted(self.prem_slots + [2]))
        cell_b = lar.derive_impact(st, self.raw_fault("CELL-B", topic="lss/port-alder/assembly/cell-b/state"))
        self.assertEqual(cell_b["slots"], self.base_slots)  # released heat slots excluded

    def test_non_fault_event_has_no_impact(self):
        ev = self.raw_fault()
        ev["payload"]["state"] = "RUNNING"
        self.assertIsNone(lar.derive_impact(lar.initial_state(), ev))


class TestThreeRunsCommonStart(Base):
    def test_all_runs_share_the_identical_initial_state(self):
        runs = [lar.replay("no_fault"), self.recovery(), lar.replay("no_action")]
        for r in runs:
            self.assertEqual(r["initial_state"], lar.initial_state(), r["run"])

    def test_replay_is_deterministic(self):
        for make in (lambda: lar.replay("no_fault"), self.recovery,
                     lambda: lar.replay("no_action"),
                     lambda: self.recovery(extra_delay_min=7)):
            self.assertEqual(json.dumps(make(), sort_keys=True), json.dumps(make(), sort_keys=True))

    def test_no_fault_full_on_time_without_incident(self):
        r = lar.replay("no_fault")
        self.assertEqual(r["started_by"], "eval_control")
        self.assertIsNone(r["incident"])
        self.assertEqual(r["writes"], [])
        self.assertFalse(any(e["payload"].get("state") == "DOWN" for e in r["events"] if "payload" in e))
        out = r["outcome"]
        self.assertEqual(out["missing_slots"], [])
        self.assertLessEqual(to_sec(out["ready"]), to_sec("09:20"))
        self.assertIs(out["full_on_time"], True)

    def test_recovery_reproduces_s1_answer_key(self):
        r = self.recovery()
        self.assertEqual(r["started_by"], "start_incident")
        self.assertEqual(r["incident"]["impact"]["slots"], self.prem_slots)
        self.assertEqual(r["incident"]["binding_component"], self.s1["binding_component"])
        out = r["outcome"]
        self.assertEqual((out["cutoff"], out["ready"], out["slack_min"]),
                         (self.s1["cutoff"], self.s1["ready"], self.s1["slack_min"]))
        self.assertEqual(out["missing_slots"], [])
        self.assertIs(out["full_on_time"], True)

    def test_no_action_misses_premium_without_automatic_partial(self):
        r = lar.replay("no_action")
        self.assertEqual(r["started_by"], "start_incident")
        self.assertIsNone(r["approval"])
        self.assertEqual(r["writes"], [])
        out = r["outcome"]
        self.assertEqual(out["missing_slots"], self.prem_slots)
        self.assertIsNone(out["ready"])
        self.assertIs(out["full_on_time"], False)
        self.assertIs(out["automatic_partial"], False)

    def test_plus_7_min_branch_misses_by_1_and_leaves_choice_to_human(self):
        sens = self.s1["sensitivity"]
        r = self.recovery(extra_delay_min=sens["added_setup_or_quality_min"])
        out = r["outcome"]
        self.assertEqual((out["ready"], out["slack_min"]), (sens["ready"], sens["slack_min"]))
        self.assertIs(out["full_on_time"], False)
        self.assertIs(out["automatic_partial"], False)
        self.assertEqual(len(out["human_options"]), len(sens["human_options"]))
        self.assertEqual(r["writes"], self.recovery()["writes"], "no option may be executed")

    def test_bad_run_arguments_are_rejected(self):
        with self.assertRaises(ValueError):
            lar.replay("s2_inbound_delay")
        with self.assertRaises(ValueError):
            lar.replay("recovery")  # approval must be explicit
        with self.assertRaises(ValueError):
            lar.replay("no_action", approve_at="08:20")


class TestApprovalGate(Base):
    def test_deadline_is_0820_and_explicit(self):
        r = self.recovery()
        self.assertEqual(r["incident"]["approval_deadline"], self.s1["approval_deadline"])
        self.assertEqual(r["approval"]["deadline"], "08:20")
        self.assertEqual(r["approval"]["approved_at"], "08:20")

    def test_approval_outside_window_is_rejected(self):
        for t in ("07:59", "08:21"):
            with self.assertRaises(ValueError, msg=t):
                lar.replay("recovery", approve_at=t)

    def test_no_write_before_approval(self):
        r = self.recovery()
        self.assertTrue(r["writes"], "recovery must record the approved writes")
        for w in r["writes"]:
            self.assertGreaterEqual(to_sec(w["at"]), to_sec(r["approval"]["approved_at"]))
            self.assertEqual(w["approval_id"], r["approval"]["id"])
        early = lar.view(r, "08:19:59")
        self.assertFalse([e for e in early if e["type"] in ("approval", "write")])

    def test_allocation_write_matches_proposal_and_only_mes_wms(self):
        r = self.recovery()
        self.assertLessEqual({w["system"] for w in r["writes"]}, {"MES", "WMS"})
        wms = [w for w in r["writes"] if w["system"] == "WMS"]
        self.assertEqual(len(wms), 1)
        self.assertEqual(wms[0]["items"], self.s1["proposed_allocation"]["components"])


class TestHeldPartsNeverUsed(Base):
    def test_holds_and_cell_a_wip_never_appear_in_writes_or_allocation(self):
        for r in (self.recovery(), self.recovery(extra_delay_min=7)):
            dump = json.dumps(r["writes"]) + json.dumps(r["incident"])
            for token in self.held_ids | {"L-2311", "WIP-A-01", "WIP-A-02", "KITS-A-PREM"}:
                self.assertNotIn(token, dump)

    def test_held_blowers_stay_quarantined_in_every_run(self):
        for r in (lar.replay("no_fault"), self.recovery(), lar.replay("no_action"),
                  self.recovery(extra_delay_min=7)):
            blw = r["inventory"]["CMP-BLOWER-VENT"]
            self.assertEqual((blw["quarantine"], blw["hold"]), (4, "HLD-BLW-2311"), r["run"])
            self.assertEqual(blw["on_hand"], blw["quarantine"] + blw["reserved"] + blw["available"])

    def test_recovery_reserves_only_available_blowers(self):
        blw = self.recovery()["inventory"]["CMP-BLOWER-VENT"]
        self.assertEqual((blw["reserved"], blw["available"]), (12, 0))


class TestEventOrderAndIngestion(Base):
    def results(self):
        return [lar.replay("no_fault"), self.recovery(), lar.replay("no_action")]

    def test_events_sorted_by_time_then_unique_seq(self):
        for r in self.results():
            keys = [(to_sec(e["t"]), e["seq"]) for e in r["events"]]
            self.assertEqual(keys, sorted(keys), r["run"])
            self.assertEqual(len({e["seq"] for e in r["events"]}), len(keys), r["run"])
            for e in r["events"]:
                self.assertGreaterEqual(to_sec(e["ingest_t"]), to_sec(e["t"]))
                self.assertGreaterEqual(to_sec(e["t"]), to_sec("08:00"), "nothing before the start")

    def test_fault_is_first_incident_event_at_0800(self):
        r = self.recovery()
        first = r["events"][0]
        self.assertEqual((first["t"], first["type"]), ("08:00", "ot_state"))
        self.assertEqual(first["payload"]["state"], "DOWN")

    def test_view_hides_records_not_yet_ingested(self):
        r = self.recovery()
        late = [e for e in r["events"] if to_sec(e["ingest_t"]) > to_sec(e["t"])]
        self.assertTrue(late, "script needs at least one late-ingested record (e.g. WO-7781 estimate)")
        for as_of in ("08:00", "08:05", "08:19:59", "08:20", "09:00", "09:20"):
            want = [e for e in r["events"]
                    if to_sec(e["t"]) <= to_sec(as_of) and to_sec(e["ingest_t"]) <= to_sec(as_of)]
            self.assertEqual(lar.view(r, as_of), want, as_of)
        e = late[0]
        self.assertNotIn(e, lar.view(r, e["t"]))
        self.assertIn(e, lar.view(r, e["ingest_t"]))


class TestCli(Base):
    def test_cli_prints_the_same_json_as_the_api(self):
        cases = [(["no_fault"], {}), (["recovery", "--approve-at", "08:20"], {"approve_at": "08:20"}),
                 (["recovery", "--approve-at", "08:20", "--extra-delay-min", "7"],
                  {"approve_at": "08:20", "extra_delay_min": 7})]
        for argv, kw in cases:
            proc = subprocess.run([sys.executable, "-B", "-m", "plant.line_a_replay", *argv],
                                  cwd=REPO, capture_output=True, text=True, timeout=30)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertEqual(json.loads(proc.stdout), lar.replay(argv[0], **kw), argv)

    def test_cli_rejects_recovery_without_approval(self):
        proc = subprocess.run([sys.executable, "-B", "-m", "plant.line_a_replay", "recovery"],
                              cwd=REPO, capture_output=True, text=True, timeout=30)
        self.assertNotEqual(proc.returncode, 0)


if __name__ == "__main__":
    unittest.main()

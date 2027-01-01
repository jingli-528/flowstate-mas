"""RED acceptance test: S1 reconciliation, canonical shared-world selector ``s1_reroute``.

Scope (Jing, S1 reconciliation only, D-023): the shared world must reproduce the
virtual-plant S1 ground truth before the step 3 harness scores runs. This file only
adds tests; it changes no fixture, simulation, trace or UI. S2, the +7 min branch,
harness and trace projection are later cycles.

Public contract (derived from plant/virtual-plant.json inputs, never its answer key)
-----------------------------------------------------------------------------------
    sw.replay("s1_reroute") -> dict in the existing shared-world shape
        {path, synthetic: True, start, end, entities, events, writes: [], outcome, ...}
    08:00  line_down      CELL-A (OP40 nutrunner fault), Cell A stays down past 09:20
    08:00  impact_derived cites the line_down; shipment SHP-0920; at-risk slots are the
                          12 premium slots 3, 6 ... 36 (derived, never pre-labelled)
    08:20  approval       SCRIPTED_APPROVER, scripted, simulation_only, cites the impact
                          (kitting 20 min must start by 08:20; D-004: approve before acting)
    09:04  staging_started SHP-0920 (Cell B: 08:00-08:06 HEAT->BASE, base 12 to 08:30,
                          BASE->PREM 10 min to 08:40, premium 12 to 09:04)
    09:14  staged         SHP-0920, qty 36 (12 released + 12 base + 12 premium), in sequence
    09:20  cutoff         SHP-0920: staged, qty 36, short 0; slack 6 min
    outcome               outbound_ready_at 09:14, on_time True, short_qty 0

    The existing contract is preserved: sw.PATHS, sw.EXTRA_PATHS, sw.ALL_PATHS and the
    line_a_repair replay are unchanged; both fixtures stay byte-identical.

    Derivation is proved without disk writes: the test swaps ``sw.VIRTUAL_PLANT_PATH``
    (the virtual-plant counterpart of ``sw.FIXTURE_PATH``, read with
    ``.read_text(encoding="utf-8")`` on every replay) for an in-memory stub.

Run from the repo root:
    python3 -B -m unittest plant.tests.test_s1_reroute -v
"""

import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

import plant.shared_world as sw  # noqa: E402

PATH = "s1_reroute"
VP = REPO / "plant" / "virtual-plant.json"
FIXTURES = (VP, REPO / "plant" / "shared-world.json")
PREMIUM_SLOTS = list(range(3, 37, 3))
# Answer-key fields of S1 (the retired line_a_replay convention: never read, only compared).
ANSWER_KEY = ("ready", "slack_min", "cell_b_timeline", "approval_deadline", "status_counts",
              "proposed_allocation", "binding_component", "sensitivity", "not_assumed")


def _hashes():
    return [hashlib.sha256(p.read_bytes()).hexdigest() for p in FIXTURES]


def _of(r, etype, subject=None):
    return [e for e in r["events"] if e["type"] == etype and subject in (None, e["subject"])]


class _TextStub:
    """In-memory stand-in for a fixture path: no file is created or written."""

    def __init__(self, data):
        self._text = json.dumps(data)

    def read_text(self, encoding="utf-8"):
        return self._text

    def read_bytes(self):
        return self._text.encode("utf-8")


class S1Reroute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sha = _hashes()
        try:
            cls.r, cls.err = sw.replay(PATH), None
        except Exception as exc:  # RED until the selector exists
            cls.r, cls.err = None, exc

    def setUp(self):
        if self.err is not None:
            self.fail(f"sw.replay({PATH!r}) not available yet: {type(self.err).__name__}: {self.err}")

    def tearDown(self):
        self.assertEqual(_hashes(), self.sha, "virtual-plant and shared-world fixtures must stay untouched")

    def test_reroute_meets_0920_with_36_sequenced_seats(self):
        r = self.r
        vp = json.loads(VP.read_text(encoding="utf-8"))
        ship = next(s for s in vp["shipments"] if s["id"] == "SHP-0920")
        lo, hi = ship["slot_range"]
        slots = [s for s in vp["sequence_slots"] if lo <= s["slot"] <= hi]

        # Same result shape and guarantees as every shared-world path.
        self.assertEqual(sw.replay(PATH), r, "deterministic")
        self.assertEqual((r["path"], r["synthetic"], r["writes"], r["start"]), (PATH, True, [], "08:00"))
        ev = r["events"]
        self.assertEqual(len({e["id"] for e in ev}), len(ev))
        self.assertEqual([e["t"] for e in ev], sorted(e["t"] for e in ev))
        for e in ev:
            self.assertIn(e["subject"], r["entities"], e["id"])

        # SHP-0920 is derived from the virtual-plant shipment: 36 OEM-sequenced slots, 09:20 cutoff.
        out = r["entities"]["SHP-0920"]
        self.assertEqual((out["kind"], out["qty"], out["cutoff"]), ("outbound_load", len(slots), ship["cutoff"]))
        self.assertEqual((len(slots), ship["cutoff"]), (36, "09:20"))
        self.assertEqual([s["oem_seq"] for s in slots], [f"NRM-{48300 + n}" for n in range(1, 37)],
                         "the 866 sequence is never rewritten")
        text = json.dumps(r["entities"])
        for label in ("BLOCKED_CELL_A", "SCHEDULED_CELL_B", "09:14"):
            self.assertNotIn(label, text, "answer-key labels and derived times are not inputs")

        # 08:00 fault -> derived impact -> scripted approval by the 08:20 kitting deadline (D-004).
        (down,) = _of(r, "line_down", "CELL-A")
        (imp,) = _of(r, "impact_derived")
        (appr,) = _of(r, "approval")
        self.assertEqual((down["t"], imp["t"], appr["t"]), ("08:00", "08:00", "08:20"))
        self.assertEqual(imp["payload"]["evidence"], [down["id"]])
        self.assertEqual((imp["payload"]["shipment"], imp["payload"]["at_risk_slots"]), ("SHP-0920", PREMIUM_SLOTS))
        self.assertEqual((appr["source"], appr["payload"]["scripted"], appr["payload"]["simulation_only"],
                          appr["payload"]["evidence"]), ("SCRIPTED_APPROVER", True, True, [imp["id"]]))
        self.assertEqual([e for e in _of(r, "line_up", "CELL-A") if sw.to_min(e["t"]) <= sw.to_min("09:20")], [],
                         "Cell A is not assumed back before the cutoff")

        # Cell B finishes the premium run at 09:04; staging 10 min -> ready 09:14, slack 6 to 09:20.
        (stg,) = _of(r, "staging_started", "SHP-0920")
        (staged,) = _of(r, "staged", "SHP-0920")
        (cut,) = _of(r, "cutoff", "SHP-0920")
        self.assertEqual((stg["t"], staged["t"], cut["t"]), ("09:04", "09:14", "09:20"))
        self.assertEqual(staged["payload"]["qty"], 36)
        self.assertEqual(sw.to_min(cut["t"]) - sw.to_min(staged["t"]), 6, "slack min")
        self.assertEqual((cut["payload"]["staged"], cut["payload"]["qty"], cut["payload"]["short_at_cutoff"],
                          cut["payload"]["evidence"]), (True, 36, 0, [staged["id"]]))
        o = r["outcome"]
        self.assertEqual((o["outbound_ready_at"], o["on_time"], o["short_qty"]), ("09:14", True, 0))

    def test_numbers_are_derived_from_virtual_plant_inputs_not_its_answer_key(self):
        base = json.loads(VP.read_text(encoding="utf-8"))

        scrambled = copy.deepcopy(base)
        s1 = scrambled["scenarios"]["S1_machine_down"]
        for k in ANSWER_KEY:
            s1[k] = None
        for slot in scrambled["sequence_slots"]:
            slot["proposed_cell"] = None
        with mock.patch.object(sw, "VIRTUAL_PLANT_PATH", _TextStub(scrambled)):
            self.assertEqual(sw.replay(PATH), self.r, "the S1 answer key must not be read")

        slower = copy.deepcopy(base)
        slower["changeovers"]["CELL-B"]["BASE->PREM"] = 12  # +2 min input change
        with mock.patch.object(sw, "VIRTUAL_PLANT_PATH", _TextStub(slower)):
            r = sw.replay(PATH)
        (staged,) = _of(r, "staged", "SHP-0920")
        self.assertEqual((staged["t"], r["outcome"]["outbound_ready_at"], r["outcome"]["on_time"]),
                         ("09:16", "09:16", True))


class Preserved(unittest.TestCase):
    """GREEN guard: adding s1_reroute must not change the existing shared-world contract."""

    def test_existing_paths_and_line_a_repair_are_preserved(self):
        self.assertEqual(tuple(sw.PATHS), ("normal", "line_a_outage", "line_a_repair", "tier2_wait",
                                           "tier2_regular", "tier2_express", "tier2_sister"))
        self.assertEqual(tuple(sw.EXTRA_PATHS), ("trailer_delay",))
        self.assertEqual(tuple(sw.ALL_PATHS), tuple(sw.PATHS) + ("trailer_delay",))
        rep = sw.replay("line_a_repair")
        self.assertEqual(rep["outcome"], {"line_stop_min": 45, "line_completed_at": "15:45",
                                          "outbound_ready_at": "16:05", "on_time": False, "short_qty": 0,
                                          "approval_deadlines": {"no_stop": None, "delivery": None}})
        (cut,) = _of(rep, "cutoff", "OUT-0920")
        self.assertEqual((cut["t"], cut["payload"]["produced"], cut["payload"]["short_at_cutoff"]), ("15:30", 112, 8))
        self.assertNotIn("SHP-0920", rep["entities"], "s1_reroute entities do not leak into the shared world paths")


if __name__ == "__main__":
    unittest.main()

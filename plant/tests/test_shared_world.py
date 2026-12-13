"""RED tests for the deterministic, synthetic shared world: plant.shared_world.

Status: RED. Jing approved "one world, one clock": a single synthetic world that a
unified browser view replaces the standalone demo entrypoints with. The old Line A
and Tier 2 regression suites stay and must keep passing.

World (same healthy start on every path)
----------------------------------------
    Line A      120 premium modules, starts 11:00 at 30/h -> complete 15:00
    Blowers     45 released -> run out at 12:30
    Primary     healthy primary inbound arrives in time (normal path)
    Outbound    120 to customer, staging 20 min, cutoff 15:30 (normal: staged 15:20)

Paths
    normal         nothing goes wrong
    line_a_outage  Line A goes down; no action
    line_a_repair  same 12:00 fault; scripted approval 12:10 of a synthetic repair
                   (25 + 10 min) -> resumes 12:45, ready 16:05, 8 not built at cutoff
    tier2_wait     Tier 2 hold notice, then the primary Tier 1 supplier confirms at
                   09:45 that the primary inbound holds the lot; nothing is done
    tier2_regular  scripted approval 10:00; alternate approved, independent,
                   proven lot of 75 by regular service: pickup +45, transit 150,
                   receipt/release/kit 45 -> usable 14:00; 90 min stop (12:30-14:00),
                   complete 16:30, staged 16:50 (late)
    tier2_express  same lot by express: pickup +20, transit 75, receipt/kit 35 ->
                   usable 12:10; no stop, complete 15:00, staged 15:20.
                   Approve by 10:20 for no stop, by 10:30 for on-time delivery
    tier2_sister   sister plant sends only its limited spare; never its reserve

Expected interface
------------------
    sw.PATHS                    tuple of the six path names above
    sw.replay(path) -> dict     {path, synthetic: True, start, end, entities,
                                 events, writes: [], outcome}
        entities  {id: {kind, ...}}; kinds include provider, service (provider,
                  level), trailer (provider), inbound_load (role, qty, service,
                  trailer, tier2_lot, approved), outbound_load (qty, cutoff), line
                  (plan_qty, rate_per_h, start), stock (released), site (role,
                  on_hand, reserve)
        events    [{id, t, type, subject, payload}] sorted by t; ids stable
        outcome   {line_stop_min, line_completed_at, outbound_ready_at, on_time,
                   short_qty, approval_deadlines}
        line_outcomes  {line_id: outcome} for LINE-A and LINE-B; ``outcome`` is LINE-A's
    Line B (all paths): 90 base modules from 08:30 at 30/h on its own released base
        kits -> complete 11:30, OUT-0944 staged 11:50, cutoff 12:00 (on time)
    Work orders WO-A-001 / WO-B-001 are entities separate from the outbound shipments.
    Trailers carry capacity_units; sw.check_move(ents, service, trailer, qty) -> problems.
    The 08:00-17:00 window is a demo window (kind demo_window), not a staffed shift.
    sw.snapshot(result, as_of) -> dict
        {as_of, event_ids, line_a {status, produced}, impact (None until
        derived), loads {id: {status, ...}}, sites {id: {on_hand, ...}}}
        built only from result events with t <= as_of (never from outcome).

Run from the repo root:
    python3 -B -m unittest plant.tests.test_shared_world -v
"""

import copy
import hashlib
import importlib
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

try:
    sw = importlib.import_module("plant.shared_world")
    IMPORT_ERROR = None
except ImportError as exc:  # RED until built
    sw, IMPORT_ERROR = None, exc

PATHS = ("normal", "line_a_outage", "line_a_repair", "tier2_wait", "tier2_regular", "tier2_express",
         "tier2_sister")
TIER2 = PATHS[3:]
FIXTURES = [REPO / "plant" / n for n in ("virtual-plant.json", "tier2-supplier-hold.json")]
SAMPLE = ("09:00", "09:44", "09:45", "10:00", "11:30", "12:30", "13:00", "14:00", "15:20", "16:50")


def hashes():
    return [hashlib.sha256(p.read_bytes()).hexdigest() for p in FIXTURES]


def of(r, etype, subject=None):
    return [e for e in r["events"] if e["type"] == etype and subject in (None, e["subject"])]


def times(r, etype, subject=None):
    return [e["t"] for e in of(r, etype, subject)]


def ids(r, kind, **match):
    return [i for i, e in r["entities"].items()
            if e["kind"] == kind and all(e.get(k) == v for k, v in match.items())]


def one(r, kind, **match):
    found = ids(r, kind, **match)
    assert len(found) == 1, (kind, match, found)
    return found[0]


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sha = hashes()
        cls.r = {p: sw.replay(p) for p in PATHS} if sw else {}

    def setUp(self):
        if sw is None:
            self.fail(f"plant.shared_world not implemented yet ({IMPORT_ERROR})")

    def tearDown(self):
        self.assertEqual(hashes(), self.sha, "existing fixtures must stay untouched")

    def snap(self, path, as_of):
        return sw.snapshot(self.r[path], as_of)


class Contract(Base):
    def test_paths_and_input_validation(self):
        self.assertEqual(tuple(sw.PATHS), PATHS)
        for bad in ("", "recovery", "Normal"):
            with self.assertRaises(ValueError):
                sw.replay(bad)
        for bad in ("9:00", "24:00", "12:60", "noon", None):
            with self.assertRaises((ValueError, TypeError)):
                sw.snapshot(self.r["normal"], bad)

    def test_deterministic_with_stable_unique_ids(self):
        for p in PATHS:
            r = self.r[p]
            self.assertEqual(sw.replay(p), r, p)
            self.assertIs(r["synthetic"], True)
            self.assertEqual(r["writes"], [], "simulation only, no writes (D-004)")
            ev = r["events"]
            self.assertEqual(len({e["id"] for e in ev}), len(ev), p)
            self.assertEqual([e["t"] for e in ev], sorted(e["t"] for e in ev), p)
            for e in ev:
                self.assertLessEqual({"id", "t", "type", "subject", "payload"}, set(e))
                self.assertIn(e["subject"], r["entities"], (p, e["id"]))

    def test_same_healthy_start_on_every_path(self):
        start = self.r["normal"]["start"]
        base = {k: v for k, v in self.snap("normal", start).items() if k != "path"}
        for p in PATHS:
            self.assertEqual(self.r[p]["start"], start, p)
            for k, v in self.r["normal"]["entities"].items():  # paths may add entities, never alter
                self.assertEqual(self.r[p]["entities"].get(k), v, (p, k))
            s = {k: v for k, v in self.snap(p, start).items() if k != "path"}
            self.assertEqual(s, base, p)
            self.assertIsNone(s["impact"])

    def test_provider_service_trailer_and_loads_are_separate_entities(self):
        for p in PATHS:
            ent = self.r[p]["entities"]
            for kind in ("service", "trailer"):
                for i in ids(self.r[p], kind):
                    self.assertEqual(ent[ent[i]["provider"]]["kind"], "provider", (p, i))
            inbound = ids(self.r[p], "inbound_load")
            self.assertTrue(inbound, p)
            for i in inbound:
                self.assertEqual(ent[ent[i]["service"]]["kind"], "service", (p, i))
                self.assertEqual(ent[ent[i]["trailer"]]["kind"], "trailer", (p, i))
            out = ent[one(self.r[p], "outbound_load", line="LINE-A")]
            self.assertEqual((out["qty"], out["cutoff"]), (120, "15:30"))
            self.assertEqual(ent[out["trailer"]]["kind"], "trailer")

    def test_snapshot_is_built_only_from_events_up_to_as_of(self):
        for p in PATHS:
            r = self.r[p]
            for t in SAMPLE:
                s = sw.snapshot(r, t)
                self.assertEqual(s["as_of"], t)
                self.assertEqual(s["event_ids"], [e["id"] for e in r["events"] if e["t"] <= t], (p, t))
                cut = {k: v for k, v in r.items() if k != "outcome"}
                cut["events"] = [e for e in r["events"] if e["t"] <= t]
                self.assertEqual(sw.snapshot(cut, t), s, (p, t))


class World(Base):
    def test_line_plan_and_released_blowers(self):
        r = self.r["normal"]
        line = r["entities"][one(r, "line", product="PREMIUM-MODULE")]
        self.assertEqual((line["plan_qty"], line["rate_per_h"], line["start"]), (120, 30, "11:00"))
        self.assertEqual(r["entities"][one(r, "stock", part="BLW-77")]["released"], 45)

    def test_normal_path_is_healthy_and_on_time(self):
        r = self.r["normal"]
        primary = one(r, "inbound_load", role="primary")
        self.assertLessEqual(times(r, "ready", primary)[0], "12:30")
        self.assertEqual(of(r, "tier2_hold_notice") + of(r, "approval") + of(r, "line_stopped"), [])
        self.assertEqual(r["outcome"] | {"approval_deadlines": None}, {
            "line_stop_min": 0, "line_completed_at": "15:00", "outbound_ready_at": "15:20",
            "on_time": True, "short_qty": 0, "approval_deadlines": None})

    def test_tier2_impact_appears_only_at_primary_confirmation(self):
        normal_primary = one(self.r["normal"], "inbound_load", role="primary")
        for p in TIER2:
            r = self.r[p]
            primary = one(r, "inbound_load", role="primary")
            self.assertEqual(primary, normal_primary)
            (notice,), (conf,) = of(r, "tier2_hold_notice"), of(r, "tier1_lot_confirmation")
            self.assertLess(notice["t"], conf["t"])
            self.assertEqual((conf["t"], times(r, "impact_derived")), ("09:45", ["09:45"]))
            self.assertEqual(conf["payload"]["tier2_lot"], notice["payload"]["lot"])
            self.assertNotIn(primary, repr(notice["payload"]), "notice alone must not name the load")
            early = self.snap(p, "09:44")
            self.assertIsNone(early["impact"], p)
            self.assertEqual(early["loads"][primary], self.snap("normal", "09:44")["loads"][primary])
            self.assertEqual(self.snap(p, "09:45")["loads"][primary]["status"], "held")
            self.assertEqual(times(r, "ready", primary), [], "held lot is never used")

    def test_tier2_paths_share_one_world_until_approval(self):
        base = self.r["tier2_wait"]
        for p in TIER2:
            self.assertEqual([e for e in self.r[p]["events"] if e["t"] < "10:00"],
                             [e for e in base["events"] if e["t"] < "10:00"], p)

    def test_scripted_approval_and_alternate_lot(self):
        self.assertEqual(of(self.r["tier2_wait"], "approval"), [])
        for p in ("tier2_regular", "tier2_express", "tier2_sister"):
            (appr,) = of(self.r[p], "approval")
            self.assertEqual(appr["t"], "10:00")
            self.assertIs(appr["payload"]["scripted"], True)
        for p, level in (("tier2_regular", "regular"), ("tier2_express", "express")):
            r = self.r[p]
            alt = r["entities"][one(r, "inbound_load", role="alternate")]
            held = of(r, "tier2_hold_notice")[0]["payload"]["lot"]
            self.assertEqual(alt["qty"], 75)
            self.assertIs(alt["approved"], True)
            self.assertIs(alt["proven"], True)
            self.assertNotEqual(alt["tier2_lot"], held, "alternate lot must be independent")
            self.assertEqual(r["entities"][alt["service"]]["level"], level)

    def test_regular_service_stops_line_and_misses_cutoff(self):
        r = self.r["tier2_regular"]
        alt = one(r, "inbound_load", role="alternate")
        self.assertEqual([times(r, t, alt) for t in ("pickup", "arrived", "ready")],
                         [["10:45"], ["13:15"], ["14:00"]])
        self.assertEqual((times(r, "line_stopped"), times(r, "line_resumed")), (["12:30"], ["14:00"]))
        o = r["outcome"]
        self.assertEqual((o["line_stop_min"], o["line_completed_at"], o["outbound_ready_at"], o["on_time"]),
                         (90, "16:30", "16:50", False))

    def test_express_service_avoids_stop_and_meets_cutoff(self):
        r = self.r["tier2_express"]
        alt = one(r, "inbound_load", role="alternate")
        self.assertEqual([times(r, t, alt) for t in ("pickup", "arrived", "ready")],
                         [["10:20"], ["11:35"], ["12:10"]])
        self.assertEqual(of(r, "line_stopped"), [])
        o = r["outcome"]
        self.assertEqual((o["line_stop_min"], o["line_completed_at"], o["outbound_ready_at"],
                          o["on_time"], o["short_qty"]), (0, "15:00", "15:20", True, 0))
        self.assertEqual(o["approval_deadlines"], {"no_stop": "10:20", "delivery": "10:30"})

    def test_wait_runs_out_and_ships_short(self):
        r = self.r["tier2_wait"]
        self.assertEqual((times(r, "line_stopped"), of(r, "line_resumed")), (["12:30"], []))
        o = r["outcome"]
        self.assertEqual((o["on_time"], o["short_qty"], o["outbound_ready_at"]), (False, 75, None))

    def test_sister_sends_only_spare_and_never_reserve(self):
        r = self.r["tier2_sister"]
        sid = one(r, "site", role="sister")
        site = r["entities"][sid]
        spare = site["on_hand"] - site["reserve"]
        self.assertTrue(0 < spare < 75, spare)
        self.assertEqual(r["entities"][one(r, "inbound_load", role="sister")]["qty"], spare)
        for t in SAMPLE + (r["end"],):
            self.assertGreaterEqual(sw.snapshot(r, t)["sites"][sid]["on_hand"], site["reserve"], t)
        self.assertFalse(r["outcome"]["on_time"])
        self.assertGreaterEqual(r["outcome"]["short_qty"], 75 - spare)

    def test_line_a_outage_without_action(self):
        r, n = self.r["line_a_outage"], self.r["normal"]
        self.assertEqual(len(of(r, "line_down")), 1)
        self.assertEqual(of(r, "approval") + of(r, "tier2_hold_notice"), [])
        primary = one(r, "inbound_load", role="primary")
        self.assertEqual(times(r, "ready", primary), times(n, "ready", primary))
        self.assertFalse(r["outcome"]["on_time"])

    def test_one_clock_drives_production(self):
        cases = (("tier2_express", "12:00", "running", 30), ("tier2_regular", "13:00", "stopped", 45),
                 ("tier2_regular", "14:30", "running", 60), ("normal", "15:00", "complete", 120),
                 ("tier2_wait", "16:00", "stopped", 45))
        for p, t, status, produced in cases:
            self.assertEqual(self.snap(p, t)["line_a"], {"status": status, "produced": produced}, (p, t))

    def test_outbound_staged_on_the_shared_clock(self):
        for p, ready in (("normal", "15:20"), ("tier2_express", "15:20"), ("tier2_regular", "16:50")):
            out = one(self.r[p], "outbound_load", line="LINE-A")
            self.assertNotEqual(self.snap(p, "15:19")["loads"][out]["status"], "staged", p)
            self.assertEqual(self.snap(p, ready)["loads"][out]["status"], "staged", p)


class TrailerDelay(Base):
    """Extra path trailer_delay: the primary freight is delayed in transit. Not one of the
    six approved PATHS (that contract is unchanged); exposed as sw.EXTRA_PATHS."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if sw:
            cls.r["trailer_delay"] = sw.replay("trailer_delay")

    def test_listed_as_extra_path_only(self):
        self.assertEqual(tuple(sw.EXTRA_PATHS), ("trailer_delay",))
        self.assertEqual(tuple(sw.ALL_PATHS), PATHS + ("trailer_delay",))

    def test_same_world_and_contract(self):
        r, n = self.r["trailer_delay"], self.r["normal"]
        self.assertEqual(sw.replay("trailer_delay"), r)
        self.assertEqual((r["synthetic"], r["writes"], r["start"], r["end"]), (True, [], n["start"], n["end"]))
        self.assertEqual(r["entities"], n["entities"], "entities must not hint at the upcoming delay")
        ev = r["events"]
        self.assertEqual(len({e["id"] for e in ev}), len(ev))
        self.assertEqual([e["t"] for e in ev], sorted(e["t"] for e in ev))

    def test_delay_not_revealed_before_signal(self):
        r, n = self.r["trailer_delay"], self.r["normal"]
        (eta,) = of(r, "eta_update")
        before = [e for e in r["events"] if e["t"] < eta["t"]]
        self.assertEqual(before, [e for e in n["events"] if e["t"] < eta["t"]])
        for t in ("08:00", "09:00", "10:00", "10:29"):
            self.assertLess(t, eta["t"])
            self.assertEqual(self.snap("trailer_delay", t), self.snap("normal", t), t)
        self.assertIsNone(self.snap("trailer_delay", "10:29")["impact"])
        self.assertIsNotNone(self.snap("trailer_delay", eta["t"])["impact"])

    def test_delayed_primary_arrives_late_and_stops_line(self):
        r, n = self.r["trailer_delay"], self.r["normal"]
        primary = one(r, "inbound_load", role="primary")
        (eta,) = of(r, "eta_update", primary)
        self.assertEqual((eta["t"], eta["payload"]["delay_min"]), ("10:30", 90))
        self.assertEqual(times(r, "arrived", primary), [eta["payload"]["new_eta"]])
        self.assertEqual(times(r, "arrived", primary), ["12:30"])
        self.assertEqual(times(r, "ready", primary), ["13:15"])
        self.assertGreater(times(r, "ready", primary)[0], times(n, "ready", primary)[0])
        (imp,) = of(r, "impact_derived")
        self.assertEqual((imp["t"], imp["payload"]["evidence"]), (eta["t"], [eta["id"]]))
        self.assertEqual(of(r, "approval") + of(r, "tier2_hold_notice") + of(r, "line_down"), [])
        self.assertEqual((times(r, "line_stopped"), times(r, "line_resumed")), (["12:30"], ["13:15"]))
        self.assertEqual(r["outcome"], {"line_stop_min": 45, "line_completed_at": "15:45",
                                        "outbound_ready_at": "16:05", "on_time": False, "short_qty": 0,
                                        "approval_deadlines": None})

    def test_impact_projection_matches_actual(self):
        r = self.r["trailer_delay"]
        proj = of(r, "impact_derived")[0]["payload"]["no_action"]
        o = r["outcome"]
        self.assertEqual((proj["completed_at"], proj["staged_at"], proj["on_time"]),
                         (o["line_completed_at"], o["outbound_ready_at"], o["on_time"]))


class Evidence(Base):
    def test_decision_time_options_at_impact(self):
        imp = of(self.r["tier2_wait"], "impact_derived")[0]["payload"]
        conf, notice = of(self.r["tier2_wait"], "tier1_lot_confirmation")[0], of(self.r["tier2_wait"], "tier2_hold_notice")[0]
        self.assertEqual(imp["evidence"], [notice["id"], conf["id"]])
        self.assertEqual((imp["shortage"], imp["runout_at"]), (75, "12:30"))
        opts = imp["options"]
        self.assertEqual(opts["express"]["approval_deadlines"], {"no_stop": "10:20", "delivery": "10:30"})
        self.assertEqual(opts["regular"]["approval_deadlines"], {"no_stop": None, "delivery": None})
        self.assertEqual(opts["sister_spare"]["qty"], 30)
        self.assertEqual(opts["sister_spare"]["commitments"]["OC-SOUTH-0931"], "kept")

    def test_approval_projection_matches_actual(self):
        for p in ("tier2_regular", "tier2_express", "tier2_sister"):
            r = self.r[p]
            (appr,) = of(r, "approval")
            proj, o = appr["payload"]["projected"], r["outcome"]
            self.assertEqual(appr["payload"]["evidence"], [of(r, "impact_derived")[0]["id"]], p)
            self.assertEqual((proj["completed_at"], proj["staged_at"], proj["on_time"], proj["short_qty"]),
                             (o["line_completed_at"], o["outbound_ready_at"], o["on_time"], o["short_qty"]), p)

    def test_loaded_is_not_usable(self):
        r = self.r["tier2_express"]
        alt = one(r, "inbound_load", role="alternate")
        mid = self.snap("tier2_express", "11:30")["loads"][alt]
        self.assertEqual((mid["loaded_qty"], mid["usable_qty"]), (75, 0))
        done = self.snap("tier2_express", "12:10")["loads"][alt]
        self.assertEqual((done["status"], done["usable_qty"]), ("ready", 75))
        held = self.snap("tier2_wait", "16:00")["loads"][one(r, "inbound_load", role="primary")]
        self.assertEqual((held["status"], held["loaded_qty"], held["usable_qty"]), ("held", 75, 0))

    def test_sister_keeps_own_commitment_trailer_and_load(self):
        r = self.r["tier2_sister"]
        sid = one(r, "site", role="sister")
        (oc,) = ids(r, "site_commitment", site=sid)
        com = r["entities"][oc]
        self.assertEqual(com["qty"], r["entities"][sid]["reserve"])
        transfer = r["entities"][one(r, "inbound_load", role="sister")]
        self.assertEqual(r["entities"][com["trailer"]]["kind"], "trailer")
        self.assertNotEqual(transfer["trailer"], com["trailer"])
        self.assertEqual(of(r, "loaded", oc) + of(r, "pickup", oc), [], "donor commitment never moves")
        end = sw.snapshot(r, r["end"])["sites"][sid]
        self.assertEqual((end["on_hand"], end["commitments"]), (com["qty"], {oc: "kept"}))

    def test_snapshot_rejects_time_outside_shift(self):
        for bad in ("07:59", "17:01"):
            with self.assertRaises(ValueError):
                sw.snapshot(self.r["normal"], bad)

    def test_cli_summary_is_read_only_json(self):
        import contextlib, io, json
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(sw.main(["all", "--summary"]), 0)
        out = json.loads(buf.getvalue())
        self.assertEqual([o["path"] for o in out], list(sw.ALL_PATHS))
        self.assertEqual(out[0]["outcome"], self.r["normal"]["outcome"])
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sw.main(["normal", "--as-of", "25:00"]), 2)


LINE_B_TIMELINE = [("08:30", "line_started", "LINE-B"), ("11:30", "line_completed", "LINE-B"),
                   ("11:30", "staging_started", "OUT-0944"), ("11:50", "staged", "OUT-0944"),
                   ("12:00", "cutoff", "OUT-0944")]


class LineB(Base):
    """Independent Line B: 90 base modules from 08:30 at 30/h on its own released base
    kits (no premium blowers), shipped on its own outbound with a 12:00 cutoff."""

    def test_fixture_declares_independent_line_b(self):
        r = self.r["normal"]
        ent = r["entities"]
        b, a = ent["LINE-B"], ent["LINE-A"]
        self.assertEqual((b["kind"], b["site"], b["product"], b["plan_qty"], b["rate_per_h"], b["start"]),
                         ("line", "PLANT-NORTH", "BASE-MODULE", 90, 30, "08:30"))
        kits = ent[b["consumes"]]
        self.assertEqual((kits["kind"], kits["part"], kits["released"]), ("stock", "KIT-BASE", 90))
        self.assertNotEqual(b["consumes"], a["consumes"])
        self.assertNotEqual(kits["part"], ent[a["consumes"]]["part"], "Line B must not use premium blowers")
        for p in sw.ALL_PATHS:
            rr = sw.replay(p) if p not in self.r else self.r[p]
            for i in ids(rr, "inbound_load"):
                self.assertNotEqual(rr["entities"][i]["part"], "KIT-BASE", (p, i))

    def test_line_b_runs_identically_on_every_path(self):
        def key(r):
            return [(e["t"], e["type"], e["subject"]) for e in r["events"]
                    if e["subject"] in ("LINE-B", "OUT-0944")]
        self.assertEqual(key(self.r["normal"]), LINE_B_TIMELINE)
        for p in sw.ALL_PATHS:
            r = self.r[p] if p in self.r else sw.replay(p)
            self.assertEqual(key(r), LINE_B_TIMELINE, p)
            self.assertEqual(r["line_outcomes"]["LINE-B"], {
                "line_stop_min": 0, "line_completed_at": "11:30", "outbound_ready_at": "11:50",
                "on_time": True, "short_qty": 0, "approval_deadlines": None}, p)
            self.assertEqual(r["line_outcomes"]["LINE-A"], r["outcome"], p)
            self.assertEqual(sorted(r["line_outcomes"]), ["LINE-A", "LINE-B"], p)

    def test_line_b_on_the_shared_clock_without_touching_blowers(self):
        s = self.snap("normal", "10:00")
        self.assertEqual(s["lines"]["LINE-B"], {"status": "running", "produced": 45})
        self.assertEqual(s["lines"]["LINE-A"], s["line_a"])
        self.assertEqual(s["stock"]["STK-BLW-NORTH"]["usable"], 45, "Line B never draws blowers")
        self.assertEqual(s["sites"]["PLANT-NORTH"]["on_hand"], 45)
        end = self.snap("normal", "12:00")
        self.assertEqual(end["lines"]["LINE-B"], {"status": "complete", "produced": 90})
        self.assertEqual(end["stock"]["STK-KIT-BASE-NORTH"]["usable"], 0)
        (cut,) = [e for e in of(self.r["normal"], "cutoff", "OUT-0944")]
        self.assertEqual((cut["payload"]["staged"], cut["payload"]["produced"]), (True, 90))


class WorkOrders(Base):
    def test_explicit_work_orders_separate_from_shipments(self):
        r = self.r["normal"]
        ent = r["entities"]
        self.assertEqual(sorted(ids(r, "work_order")), ["WO-A-001", "WO-B-001"])
        for wo_id, lid, out_id, qty, start in (("WO-A-001", "LINE-A", "OUT-0920", 120, "11:00"),
                                               ("WO-B-001", "LINE-B", "OUT-0944", 90, "08:30")):
            wo, out = ent[wo_id], ent[out_id]
            self.assertEqual((wo["line"], wo["qty"], wo["start"], wo["product"], wo["ships_on"]),
                             (lid, qty, start, ent[lid]["product"], out_id))
            self.assertEqual((out["kind"], out["work_order"], out["line"], out["qty"]),
                             ("outbound_load", wo_id, lid, qty))
            self.assertNotEqual(wo_id, out_id)
        self.assertEqual(ent["OUT-0944"]["cutoff"], "12:00")


class MoveChecks(Base):
    """Trailers declare a capacity in load units (one unit per part or module); a move is
    only accepted if the service's provider owns the trailer and the quantity fits."""

    def test_every_trailer_has_capacity_and_every_move_fits(self):
        for p in PATHS:
            r = self.r[p]
            ent = r["entities"]
            for t in ids(r, "trailer"):
                cap = ent[t]["capacity_units"]
                self.assertTrue(isinstance(cap, int) and cap > 0, (p, t))
            for kind in ("inbound_load", "outbound_load", "site_commitment"):
                for i in ids(r, kind):
                    ld = ent[i]
                    self.assertEqual(sw.check_move(ent, ld["service"], ld["trailer"], ld["qty"]), [], (p, i))

    def test_check_move_rejects_mismatch_and_overload(self):
        ent = sw.canonical_entities()
        self.assertEqual(sw.check_move(ent, "SVC-EXP", "VAN-S-0071", 75), [])
        self.assertTrue(sw.check_move(ent, "SVC-EXP", "TRL-N-0533", 75), "provider mismatch accepted")
        self.assertTrue(sw.check_move(ent, "SVC-SHUTTLE", "TRL-IP-0208",
                                      ent["TRL-IP-0208"]["capacity_units"] + 1), "overload accepted")
        self.assertTrue(sw.check_move(ent, "SVC-NOPE", "VAN-S-0071", 1))
        self.assertTrue(sw.check_move(ent, "SVC-EXP", "LINE-A", 1))

    def test_approval_refuses_an_incompatible_or_overfull_move(self):
        fx = sw._load_fixture()
        bad = copy.deepcopy(fx)
        bad["responses"]["express"]["trailer"] = "TRL-N-0533"  # NorthLine trailer on a Swift service
        with self.assertRaisesRegex(ValueError, "move rejected"):
            sw._World(bad, "tier2_express").run()
        small = copy.deepcopy(fx)
        small["entities"]["VAN-S-0071"]["capacity_units"] = 50  # 75 units cannot fit
        with self.assertRaisesRegex(ValueError, "move rejected"):
            sw._World(small, "tier2_express").run()
        events = sw._World(copy.deepcopy(fx), "tier2_express").run()
        self.assertEqual([e["subject"] for e in events if e["type"] == "booked"], ["IN-ALT-0071"])


class LineARepair(Base):
    """Scripted Line A recovery (Jing-authorized): the same 12:00 Line A fault as the no-action
    path, then a separate scripted approval at 12:10 of an explicitly synthetic maintenance
    repair on Line A itself (25 min repair + 10 min verification -> resumes 12:45). 90 modules
    remain at 30/h, so the line finishes 15:45 and the outbound is ready 16:05, missing the
    15:30 cutoff with 8 modules not yet built. Line B and every commitment stay unchanged."""

    OUT, NO = "line_a_repair", "line_a_outage"

    def test_same_start_and_same_injected_fault_as_no_action(self):
        r, n = self.r[self.OUT], self.r[self.NO]
        (down,), (down_n,) = of(r, "line_down"), of(n, "line_down")
        self.assertEqual(down, down_n)
        self.assertEqual((down["t"], down["subject"]), ("12:00", "LINE-A"))
        self.assertEqual([e for e in r["events"] if e["t"] < "12:10"], [e for e in n["events"] if e["t"] < "12:10"])
        extra = set(r["entities"]) - set(n["entities"])
        self.assertEqual(extra, {"MWO-A-0001"})
        mwo = r["entities"]["MWO-A-0001"]
        (appr,) = of(r, "approval")
        self.assertEqual((mwo["kind"], mwo["line"], mwo["added_by"], mwo["synthetic"]),
                         ("maintenance_order", "LINE-A", appr["id"], True))
        for m in range(sw.to_min("08:00"), sw.to_min("12:10")):
            t = sw.fmt(m)
            self.assertEqual(sw.snapshot(r, t), sw.snapshot(n, t), t)

    def test_decision_time_option_on_both_paths(self):
        for p in (self.NO, self.OUT):
            (imp,) = of(self.r[p], "impact_derived")
            pl = imp["payload"]
            self.assertEqual((imp["t"], pl["cause"], pl["evidence"]), ("12:00", "line_down", [of(self.r[p], "line_down")[0]["id"]]))
            self.assertEqual((pl["no_action"]["completed_at"], pl["no_action"]["short_qty"],
                              pl["no_action"]["short_at_cutoff"]), (None, 90, 90))
            self.assertEqual(list(pl["options"]), ["maintenance_repair"], p)
            o = pl["options"]["maintenance_repair"]
            self.assertEqual((o["kind"], o["line"], o["repair_min"], o["verify_min"], o["resume_at"]),
                             ("line_repair", "LINE-A", 25, 10, "12:35"))
            self.assertEqual((o["projected"]["completed_at"], o["projected"]["staged_at"], o["projected"]["on_time"],
                              o["projected"]["short_at_cutoff"]), ("15:35", "15:55", False, 3))
            self.assertEqual(o["approval_deadlines"], {"no_stop": None, "delivery": None},
                             "after a 12:00 fault there is no approval time that still meets 15:30")
            self.assertTrue(o["synthetic"])

    def test_scripted_approval_is_separate_and_after_the_impact(self):
        r = self.r[self.OUT]
        (imp,), (appr,) = of(r, "impact_derived"), of(r, "approval")
        self.assertEqual(of(self.r[self.NO], "approval"), [])
        self.assertEqual((appr["t"], appr["subject"], appr["source"]), ("12:10", "MWO-A-0001", "SCRIPTED_APPROVER"))
        self.assertLess(imp["t"], appr["t"])
        p = appr["payload"]
        self.assertEqual((p["option"], p["scripted"], p["simulation_only"], p["line"], p["evidence"]),
                         ("maintenance_repair", True, True, "LINE-A", [imp["id"]]))
        self.assertEqual((p["repair_min"], p["verify_min"], p["resume_at"]), (25, 10, "12:45"))
        self.assertEqual(p["commitments"], {"OUT-0920": "late", "OC-SOUTH-0931": "kept", "OUT-0944": "on_time"})

    def test_recovery_outcome_is_derived_on_line_a(self):
        r = self.r[self.OUT]
        self.assertEqual([(e["t"], e["type"]) for e in r["events"] if e["subject"] == "LINE-A"
                          and e["type"] in ("line_down", "line_up", "line_resumed", "line_completed")],
                         [("12:00", "line_down"), ("12:45", "line_up"), ("12:45", "line_resumed"),
                          ("15:45", "line_completed")])
        self.assertEqual(r["outcome"], {"line_stop_min": 45, "line_completed_at": "15:45",
                                        "outbound_ready_at": "16:05", "on_time": False, "short_qty": 0,
                                        "approval_deadlines": {"no_stop": None, "delivery": None}})
        (cut,) = of(r, "cutoff", "OUT-0920")
        self.assertEqual((cut["t"], cut["payload"]["staged"], cut["payload"]["produced"],
                          cut["payload"]["short_at_cutoff"]), ("15:30", False, 112, 8))
        self.assertEqual(self.snap(self.OUT, "15:30")["line_a"], {"status": "running", "produced": 112},
                         "cutoff count must match the point-in-time view")
        proj = of(r, "approval")[0]["payload"]["projected"]
        self.assertEqual((proj["completed_at"], proj["staged_at"], proj["on_time"], proj["short_qty"],
                          proj["short_at_cutoff"]), ("15:45", "16:05", False, 0, 8))

    def test_recovery_versus_no_action(self):
        rep, no = self.r[self.OUT]["outcome"], self.r[self.NO]["outcome"]
        self.assertEqual((no["line_stop_min"], no["outbound_ready_at"], no["short_qty"]), (300, None, 90))
        self.assertEqual((rep["line_stop_min"], rep["outbound_ready_at"], rep["short_qty"]), (45, "16:05", 0))
        (cut_no,) = of(self.r[self.NO], "cutoff", "OUT-0920")
        self.assertEqual(cut_no["payload"]["short_at_cutoff"], 90)

    def test_line_b_commitments_and_sequence_unchanged(self):
        r, n = self.r[self.OUT], self.r["normal"]
        self.assertEqual(r["line_outcomes"]["LINE-B"], n["line_outcomes"]["LINE-B"])
        for k in ("WO-A-001", "WO-B-001", "OUT-0920", "OUT-0944", "OC-SOUTH-0931", "LINE-A", "LINE-B"):
            self.assertEqual(r["entities"][k], n["entities"][k], k)
        self.assertEqual(sorted(ids(r, "inbound_load")), sorted(ids(n, "inbound_load")), "no supply invented")
        self.assertEqual([e for e in r["events"] if e["subject"] in ("LINE-B", "OUT-0944")],
                         [e for e in n["events"] if e["subject"] in ("LINE-B", "OUT-0944")])
        self.assertEqual(sw.snapshot(r, r["end"])["sites"]["PLANT-SOUTH"]["commitments"], {"OC-SOUTH-0931": "kept"})

    def test_no_delivery_or_loading_claims(self):
        r = self.r[self.OUT]
        self.assertEqual(r["writes"], [])
        types = {e["type"] for e in r["events"]}
        for claim in ("departed", "shipped", "delivered", "loaded_outbound"):
            self.assertNotIn(claim, types)
        self.assertEqual(of(r, "loaded", "OUT-0920") + of(r, "pickup", "OUT-0920"), [])

    def test_downtime_and_readiness_are_derived_not_stored(self):
        text = sw.FIXTURE_PATH.read_text()
        for derived in ("12:45", "15:45", "16:05", "15:55", "12:35"):
            self.assertNotIn(derived, text)
        fx = copy.deepcopy(sw._load_fixture())
        fx["responses"]["maintenance_repair"]["repair_min"] = 15
        ev = sw._World(fx, self.OUT).run()
        self.assertEqual([e["t"] for e in ev if e["type"] == "line_resumed" and e["subject"] == "LINE-A"], ["12:35"])

    def test_repair_requires_a_known_fault_on_its_line(self):
        fx = copy.deepcopy(sw._load_fixture())
        fx["paths"][self.OUT] = [{"type": "approval", "at": "12:10", "option": "maintenance_repair"}]
        with self.assertRaises(ValueError):
            sw._World(fx, self.OUT).run()
        fx = copy.deepcopy(sw._load_fixture())
        fx["paths"]["tier2_wait"] = ["tier2_hold", {"type": "approval", "at": "10:00", "option": "maintenance_repair"}]
        with self.assertRaises(ValueError):
            sw._World(fx, "tier2_wait").run()

    def test_tier2_options_do_not_include_the_repair(self):
        imp = of(self.r["tier2_wait"], "impact_derived")[0]["payload"]
        self.assertEqual(list(imp["options"]), ["regular", "express", "sister_spare"])

    def test_cli_summary_shows_cutoff_outcome(self):
        import contextlib, io, json
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(sw.main([self.OUT, "--summary"]), 0)
        out = json.loads(buf.getvalue())
        self.assertEqual(out["outcome"], self.r[self.OUT]["outcome"])
        self.assertEqual(out["cutoffs"]["OUT-0920"], {"t": "15:30", "staged": False, "produced": 112, "qty": 120,
                                                      "short_at_cutoff": 8})
        self.assertEqual(out["approval"], {"t": "12:10", "option": "maintenance_repair", "line": "LINE-A",
                                           "resume_at": "12:45", "scripted": True, "simulation_only": True})
        self.assertIn({"t": "12:45", "type": "line_up", "subject": "LINE-A"}, out["timeline"])


class DemoWindow(Base):
    def test_window_is_0800_to_1700_and_not_a_staffed_shift(self):
        r = self.r["normal"]
        self.assertEqual((r["start"], r["end"]), ("08:00", "17:00"))
        (wid,) = ids(r, "demo_window")
        self.assertEqual((r["entities"][wid]["start"], r["entities"][wid]["end"]), ("08:00", "17:00"))
        for p in PATHS:
            kinds = {e["kind"] for e in self.r[p]["entities"].values()}
            self.assertNotIn("shift", kinds)
            self.assertFalse([e for e in self.r[p]["events"] if "shift" in e["type"]], p)
        self.assertEqual((times(r, "window_open"), times(r, "window_close")), (["08:00"], ["17:00"]))
        self.assertNotIn("shift", sw.FIXTURE_PATH.read_text().lower())


if __name__ == "__main__":
    unittest.main()

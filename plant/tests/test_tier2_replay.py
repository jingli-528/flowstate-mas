"""Tests for the synthetic Tier 2 supplier-hold replay: plant.tier2_replay.

Status: implemented. Jing explicitly approved the plan and this deterministic
Tier 2 simulation (D-020, PROJECT-PLAN v0.8 section 4f); the module is built on
branch hermes/tier2-supply-replay, review pending, and is not deployed. The S2
replay still needs its own go-ahead (D-016).

Scenario (independent, synthetic, deterministic)
------------------------------------------------
Not read from plant/virtual-plant.json and not the S2 inbound-delay case. A Tier 2
sub-supplier puts a component lot on quality hold. Only when the Tier 1 supplier
confirms which inbound lot contains it does the local plant learn its shortage.

    Local plant   premium demand 12, released on hand 4, inbound lot 8 (now held)
                  -> shortage 8; kitted parts needed by 12:00 (shipment cutoff 13:00)
    Donor plant   released 12, own commitment 8 -> spare 4

    Options (scripted approval at 09:30, simulation only):
      full_transfer        donor sends 8: local met, donor short 4
      spare_transfer       donor sends 4: donor met, local short 4
      express_replacement  8 expedited from an alternate source: both met, highest
                           cost, but only if approved by 09:35
      wait                 nothing moves: local short 8, donor met

Timeline (event time t / ingest time ingest_t)
    09:00 / 09:05  tier2_hold_notice        Tier 2 lot on hold; names no Tier 1 lot,
                                            ASN or customer shipment
    09:12 / 09:15  tier1_lot_confirmation   inbound lot IN-LOT-2208 (8) on ASN
                                            ASN-T1-5521 contains the held Tier 2 lot
    09:15 / 09:15  impact_derived           local shortage 8, from the confirmation
    09:30          approval (scripted; absent for wait)
    then per option: pickup -> arrived -> received -> quality_released -> kitted
    12:00          need_by checkpoint

    Lead times: transfer pickup approval+30, transit 60; express pickup
    approval+45, transit 50; receiving 15; incoming quality 20; kitting 15.

Expected interface (proposed)
-----------------------------
    from plant import tier2_replay as t2

    t2.OPTIONS == ("full_transfer", "spare_transfer", "express_replacement", "wait")

    t2.initial_state() -> dict
        Healthy start, before any notice: clock "09:00", incidents [], writes [],
        local {site, demand, released, inbound: {lot, asn, qty, status}, need_by,
        shipment, cutoff}, donor {site, released, commitment},
        lead_times {transfer: {pickup_after_approval_min, transit_min},
        express: {...}, receiving_min, quality_min, kitting_min}.

    t2.replay(option, *, approve_at=None) -> dict
        approve_at defaults to "09:30" for every option except wait, where it is
        forbidden. Returns {scenario, synthetic, option, initial_state, events,
        approval, writes, outcome}. events: [{t, seq, ingest_t, type, source,
        payload}] sorted by (t, seq). outcome: {need_by, approval_deadline,
        local {demand, released_before, shortage, received_by_need_by,
        available_at_need_by, met, short, kitted_at, slack_min},
        donor {released, commitment, spare, transferred, remaining, met, short},
        cost {amount, currency, source}}.

    t2.view(result, as_of) -> list
        Events with t <= as_of and ingest_t <= as_of (no future leakage).

Run from the repo root:
    python3 -B -m unittest plant.tests.test_tier2_replay -v
"""

import contextlib
import copy
import hashlib
import importlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
FIXTURE = REPO / "plant" / "virtual-plant.json"
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

try:
    t2 = importlib.import_module("plant.tier2_replay")
    IMPORT_ERROR = None
except ImportError as exc:  # RED: expected until the module is built
    t2 = None
    IMPORT_ERROR = exc

from plant import line_a_replay as lar  # noqa: E402  (Line A must keep working)

OPTIONS = ("full_transfer", "spare_transfer", "express_replacement", "wait")
MOVES = ("full_transfer", "spare_transfer", "express_replacement")
LOGISTICS = ("pickup", "arrived", "received", "quality_released", "kitted")
AFFECTED_IDS = ("IN-LOT-2208", "ASN-T1-5521")

# Expected logistics timings per option at the default 09:30 approval.
TIMINGS = {
    "full_transfer": {"pickup": "10:00", "arrived": "11:00", "received": "11:15",
                      "quality_released": "11:35", "kitted": "11:50"},
    "spare_transfer": {"pickup": "10:00", "arrived": "11:00", "received": "11:15",
                       "quality_released": "11:35", "kitted": "11:50"},
    "express_replacement": {"pickup": "10:15", "arrived": "11:05", "received": "11:20",
                            "quality_released": "11:40", "kitted": "11:55"},
}
QTY = {"full_transfer": 8, "spare_transfer": 4, "express_replacement": 8, "wait": 0}


def to_sec(t):
    parts = [int(x) for x in t.split(":")]
    return parts[0] * 3600 + parts[1] * 60 + (parts[2] if len(parts) > 2 else 0)


def mins(a, b):
    return (to_sec(b) - to_sec(a)) // 60


def fixture_hash():
    return hashlib.sha256(FIXTURE.read_bytes()).hexdigest()


def first(result, etype):
    return next(e for e in result["events"] if e["type"] == etype)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_sha = fixture_hash()

    def setUp(self):
        if t2 is None:
            self.fail(f"plant.tier2_replay not implemented yet ({IMPORT_ERROR})")

    def tearDown(self):
        self.assertEqual(fixture_hash(), self.fixture_sha, "virtual-plant.json must stay untouched")

    def runs(self):
        return {o: t2.replay(o) for o in OPTIONS}

    def assert_side(self, side, **want):
        self.assertEqual({k: side[k] for k in want}, want)


class TestHealthyStart(Base):
    def test_options_are_exactly_the_four(self):
        self.assertEqual(tuple(t2.OPTIONS), OPTIONS)

    def test_initial_state_numbers(self):
        st = t2.initial_state()
        self.assertEqual(st["clock"], "09:00")
        self.assertEqual((st["incidents"], st["writes"]), ([], []))
        loc, don = st["local"], st["donor"]
        self.assertEqual((loc["demand"], loc["released"]), (12, 4))
        self.assertEqual((loc["inbound"]["lot"], loc["inbound"]["asn"], loc["inbound"]["qty"]),
                         ("IN-LOT-2208", "ASN-T1-5521", 8))
        self.assertEqual(loc["released"] + loc["inbound"]["qty"], loc["demand"],
                         "healthy plan covers demand exactly")
        self.assertEqual((loc["need_by"], loc["cutoff"]), ("12:00", "13:00"))
        self.assertEqual((don["released"], don["commitment"]), (12, 8))
        self.assertNotEqual(loc["site"], don["site"])

    def test_inbound_lot_is_healthy_before_any_notice(self):
        st = t2.initial_state()
        self.assertNotIn(st["local"]["inbound"]["status"], ("ON_HOLD", "HELD", "QUARANTINE"))
        # lead_times is master data (it names the express mode); only the site records must be clean.
        dump = json.dumps({k: st[k] for k in ("local", "donor", "incidents")}, sort_keys=True).lower()
        for token in ("hold", "shortage", "short", "approval", "express", "spare", "t2-lot"):
            self.assertNotIn(token, dump, f"incident token {token!r} leaked into the healthy start")

    def test_lead_times_declared(self):
        lt = t2.initial_state()["lead_times"]
        self.assertEqual(lt["transfer"], {"pickup_after_approval_min": 30, "transit_min": 60})
        self.assertEqual(lt["express"], {"pickup_after_approval_min": 45, "transit_min": 50})
        self.assertEqual((lt["receiving_min"], lt["quality_min"], lt["kitting_min"]), (15, 20, 15))

    def test_initial_state_is_shared_and_a_fresh_copy(self):
        runs = self.runs()
        for o in OPTIONS:
            self.assertEqual(runs[o]["initial_state"], t2.initial_state(), o)
        a = t2.initial_state()
        a["local"]["released"] = 999
        self.assertEqual(t2.initial_state()["local"]["released"], 4)

    def test_synthetic_and_independent_of_line_a(self):
        for o, r in self.runs().items():
            self.assertIs(r["synthetic"], True, o)
            self.assertEqual(r["scenario"], "T2_supplier_hold", o)
            dump = json.dumps(r, sort_keys=True)
            for token in ("SHP-0920", "CELL-A", "WO-7781", "S1_machine_down", "S2_inbound_delay"):
                self.assertNotIn(token, dump, f"{o}: Line A / fixture id {token!r} in Tier 2 replay")


class TestNoticeThenConfirmation(Base):
    def test_notice_precedes_confirmation_and_both_are_timestamped(self):
        for o, r in self.runs().items():
            n, c = first(r, "tier2_hold_notice"), first(r, "tier1_lot_confirmation")
            self.assertEqual((n["t"], n["ingest_t"]), ("09:00", "09:05"), o)
            self.assertEqual((c["t"], c["ingest_t"]), ("09:12", "09:15"), o)
            self.assertLess(to_sec(n["t"]), to_sec(c["t"]))
            self.assertLess(to_sec(n["ingest_t"]), to_sec(c["ingest_t"]))
            self.assertNotEqual(n["source"], c["source"], "notice from Tier 2, confirmation from Tier 1")

    def test_notice_names_no_affected_tier1_lot_or_shipment(self):
        r = t2.replay("wait")
        n = first(r, "tier2_hold_notice")
        self.assertTrue(n["payload"].get("lot"), "the notice must name the held Tier 2 lot")
        dump = json.dumps(n, sort_keys=True)
        shp = r["initial_state"]["local"]["shipment"]
        for token in AFFECTED_IDS + (shp,):
            self.assertNotIn(token, dump, f"Tier 2 notice must not know {token!r}")

    def test_confirmation_links_inbound_lot_to_tier2_lot(self):
        r = t2.replay("wait")
        n, c = first(r, "tier2_hold_notice"), first(r, "tier1_lot_confirmation")
        p = c["payload"]
        self.assertEqual((p["inbound_lot"], p["asn"], p["qty"]), ("IN-LOT-2208", "ASN-T1-5521", 8))
        self.assertEqual(p["tier2_lot"], n["payload"]["lot"])

    def test_impact_derived_only_after_confirmation_is_ingested(self):
        for o, r in self.runs().items():
            c, imp = first(r, "tier1_lot_confirmation"), first(r, "impact_derived")
            self.assertGreaterEqual(to_sec(imp["t"]), to_sec(c["ingest_t"]), o)
            self.assertEqual(imp["t"], "09:15", o)
            self.assertEqual(imp["payload"]["shortage"], 8, o)
            self.assertIn(c["seq"], imp["payload"]["evidence_seqs"], "impact cites the confirmation")

    def test_view_leaks_nothing_before_ingestion(self):
        r = t2.replay("express_replacement")
        shp = r["initial_state"]["local"]["shipment"]
        self.assertEqual(t2.view(r, "09:04:59"), [], "notice (t 09:00) not visible until ingested 09:05")
        self.assertEqual([e["type"] for e in t2.view(r, "09:05")], ["tier2_hold_notice"])
        for as_of in ("09:05", "09:12", "09:14:59"):
            seen = t2.view(r, as_of)
            self.assertNotIn("tier1_lot_confirmation", [e["type"] for e in seen], as_of)
            self.assertNotIn("impact_derived", [e["type"] for e in seen], as_of)
            dump = json.dumps(seen, sort_keys=True)
            for token in AFFECTED_IDS + (shp,):
                self.assertNotIn(token, dump, f"{token!r} leaked at {as_of}")
        types = [e["type"] for e in t2.view(r, "09:15")]
        self.assertIn("tier1_lot_confirmation", types)
        self.assertIn("impact_derived", types)

    def test_view_is_the_ingest_filter(self):
        for o, r in self.runs().items():
            for as_of in ("09:00", "09:05", "09:15", "09:30", "10:00", "11:50", "12:00", "13:00"):
                want = [e for e in r["events"]
                        if to_sec(e["t"]) <= to_sec(as_of) and to_sec(e["ingest_t"]) <= to_sec(as_of)]
                self.assertEqual(t2.view(r, as_of), want, f"{o} @ {as_of}")


class TestEventOrderAndDeterminism(Base):
    def test_sorted_unique_seq_and_ingest_not_before_event(self):
        for o, r in self.runs().items():
            keys = [(to_sec(e["t"]), e["seq"]) for e in r["events"]]
            self.assertEqual(keys, sorted(keys), o)
            self.assertEqual(len({k[1] for k in keys}), len(keys), o)
            for e in r["events"]:
                self.assertGreaterEqual(to_sec(e["ingest_t"]), to_sec(e["t"]), e)
                self.assertGreaterEqual(to_sec(e["t"]), to_sec("09:00"), "nothing before the start")

    def test_replay_is_deterministic(self):
        for o in OPTIONS:
            self.assertEqual(t2.replay(o), t2.replay(o), o)

    def test_result_is_not_shared_state(self):
        a = t2.replay("full_transfer")
        b = copy.deepcopy(a)
        a["events"].clear()
        a["outcome"]["local"]["met"] = None
        self.assertEqual(t2.replay("full_transfer"), b)


class TestLogisticsTiming(Base):
    def test_moves_follow_pickup_receiving_quality_kitting_timings(self):
        lt = t2.initial_state()["lead_times"]
        for o in MOVES:
            r = t2.replay(o)
            got = {k: first(r, k)["t"] for k in LOGISTICS}
            self.assertEqual(got, TIMINGS[o], o)
            mode = lt["express" if o == "express_replacement" else "transfer"]
            self.assertEqual(mins(r["approval"]["at"], got["pickup"]), mode["pickup_after_approval_min"], o)
            self.assertEqual(mins(got["pickup"], got["arrived"]), mode["transit_min"], o)
            self.assertEqual(mins(got["arrived"], got["received"]), lt["receiving_min"], o)
            self.assertEqual(mins(got["received"], got["quality_released"]), lt["quality_min"], o)
            self.assertEqual(mins(got["quality_released"], got["kitted"]), lt["kitting_min"], o)
            for k in LOGISTICS:
                self.assertEqual(first(r, k)["payload"]["qty"], QTY[o], (o, k))

    def test_transfers_pick_up_at_the_donor_express_does_not(self):
        donor = t2.initial_state()["donor"]["site"]
        for o in ("full_transfer", "spare_transfer"):
            self.assertEqual(first(t2.replay(o), "pickup")["payload"]["from"], donor, o)
        self.assertNotEqual(first(t2.replay("express_replacement"), "pickup")["payload"]["from"], donor)

    def test_parts_are_usable_only_after_quality_release(self):
        for o in MOVES:
            r = t2.replay(o)
            q, k = first(r, "quality_released"), first(r, "kitted")
            self.assertLess(to_sec(first(r, "received")["t"]), to_sec(q["t"]), o)
            self.assertLess(to_sec(q["t"]), to_sec(k["t"]), o)

    def test_wait_moves_nothing(self):
        r = t2.replay("wait")
        types = {e["type"] for e in r["events"]}
        self.assertFalse(types & set(LOGISTICS), types)
        self.assertNotIn("approval", types)
        self.assertIsNone(r["approval"])

    def test_need_by_checkpoint_in_every_run(self):
        for o, r in self.runs().items():
            nb = first(r, "need_by")
            self.assertEqual(nb["t"], "12:00", o)
            self.assertEqual(r["outcome"]["need_by"], "12:00", o)


class TestOutcomes(Base):
    def test_shortage_and_spare_are_derived(self):
        for o, r in self.runs().items():
            loc, don = r["outcome"]["local"], r["outcome"]["donor"]
            self.assert_side(loc, demand=12, released_before=4, shortage=8)
            self.assert_side(don, released=12, commitment=8, spare=4)
            self.assertEqual(loc["available_at_need_by"], loc["released_before"] + loc["received_by_need_by"], o)
            self.assertEqual(loc["short"], max(0, loc["demand"] - loc["available_at_need_by"]), o)
            self.assertEqual(loc["met"], loc["short"] == 0, o)
            self.assertEqual(don["remaining"], don["released"] - don["transferred"], o)
            self.assertEqual(don["short"], max(0, don["commitment"] - don["remaining"]), o)
            self.assertEqual(don["met"], don["short"] == 0, o)

    def test_full_transfer_saves_local_at_donors_cost(self):
        o = t2.replay("full_transfer")["outcome"]
        self.assert_side(o["local"], received_by_need_by=8, met=True, short=0, kitted_at="11:50", slack_min=10)
        self.assert_side(o["donor"], transferred=8, remaining=4, met=False, short=4)

    def test_spare_transfer_keeps_donor_but_misses_local(self):
        o = t2.replay("spare_transfer")["outcome"]
        self.assert_side(o["local"], received_by_need_by=4, met=False, short=4, kitted_at="11:50")
        self.assert_side(o["donor"], transferred=4, remaining=8, met=True, short=0)

    def test_express_replacement_saves_both(self):
        o = t2.replay("express_replacement")["outcome"]
        self.assertEqual(o["approval_deadline"], "09:35")
        self.assert_side(o["local"], received_by_need_by=8, met=True, short=0, kitted_at="11:55", slack_min=5)
        self.assert_side(o["donor"], transferred=0, remaining=12, met=True, short=0)

    def test_wait_misses_local(self):
        o = t2.replay("wait")["outcome"]
        self.assert_side(o["local"], received_by_need_by=0, available_at_need_by=4, met=False, short=8,
                         kitted_at=None)
        self.assert_side(o["donor"], transferred=0, remaining=12, met=True, short=0)

    def test_outcomes_are_explicitly_different(self):
        sig = {o: (r["outcome"]["local"]["met"], r["outcome"]["donor"]["met"],
                   r["outcome"]["local"]["short"], r["outcome"]["donor"]["short"])
               for o, r in self.runs().items()}
        self.assertEqual(len(set(sig.values())), len(OPTIONS), sig)
        both = [o for o, s in sig.items() if s[0] and s[1]]
        self.assertEqual(both, ["express_replacement"])

    def test_express_costs_most_and_every_cost_is_cited(self):
        cost = {o: r["outcome"]["cost"] for o, r in self.runs().items()}
        for o, c in cost.items():
            self.assertEqual(c["currency"], "USD", o)
            self.assertIsInstance(c["amount"], int, o)
            if o != "wait":
                self.assertTrue(c["source"], f"{o}: cost needs a cited source")
        self.assertEqual(cost["wait"]["amount"], 0)
        self.assertGreater(cost["express_replacement"]["amount"], cost["full_transfer"]["amount"])
        self.assertGreater(cost["express_replacement"]["amount"], cost["spare_transfer"]["amount"])
        self.assertGreater(cost["full_transfer"]["amount"], 0)


class TestApprovalTiming(Base):
    def test_default_scripted_approval_at_0930(self):
        for o in MOVES:
            r = t2.replay(o)
            self.assertEqual(r["approval"], {"at": "09:30", "option": o, "scripted": True}, o)
            self.assertEqual(first(r, "approval")["t"], "09:30")

    def test_express_approved_at_deadline_still_meets_with_zero_slack(self):
        o = t2.replay("express_replacement", approve_at="09:35")["outcome"]
        self.assert_side(o["local"], met=True, kitted_at="12:00", slack_min=0)

    def test_express_approved_late_misses_local(self):
        r = t2.replay("express_replacement", approve_at="09:45")
        self.assertEqual(first(r, "kitted")["t"], "12:10")
        self.assert_side(r["outcome"]["local"], received_by_need_by=0, met=False, short=8, kitted_at="12:10")
        self.assertTrue(r["outcome"]["donor"]["met"])
        self.assertGreater(r["outcome"]["cost"]["amount"], 0, "late express is still paid for")

    def test_bad_arguments_are_rejected(self):
        for kwargs in ({"option": "air_freight"}, {"option": "wait", "approve_at": "09:30"},
                       {"option": "full_transfer", "approve_at": "09:10"},  # before impact is known
                       {"option": "full_transfer", "approve_at": "9.30"}):
            with self.assertRaises(ValueError, msg=kwargs):
                t2.replay(**kwargs)


class TestNoOperationalWrites(Base):
    def test_no_writes_in_any_run(self):
        for o, r in self.runs().items():
            self.assertEqual(r["writes"], [], o)
            self.assertNotIn("write", {e["type"] for e in r["events"]}, o)

    def test_approval_is_scripted_and_events_are_not_commands(self):
        for o, r in self.runs().items():
            for e in r["events"]:
                self.assertNotIn("cmd", json.dumps(e).lower(), (o, e))
            if r["approval"] is not None:
                self.assertIs(r["approval"]["scripted"], True)


def patched_fixture(mutate):
    """Patch the Tier 2 fixture loader with a mutated fresh copy (the file is never written)."""
    real = t2._load_fixture

    def fake():
        fx = real()
        mutate(fx)
        return fx
    return mock.patch.object(t2, "_load_fixture", fake)


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = t2.main(argv)
        except SystemExit as exc:  # argparse usage errors
            code = exc.code
    return code, out.getvalue(), err.getvalue()


class TestExactTimeFormats(Base):
    """Times are exactly ASCII HH:MM or HH:MM:SS: no trailing newline, no non-ASCII digits."""

    BAD = ("09:30\n", "09:30\r\n", "\n09:30", "09:30 ", "9:30", "09:3", "٠٩:٣٠", "０９:３０", "09:30:5",
           "09:30:00\n", "09:30:٠٠")

    def test_to_sec_rejects_non_exact_ascii(self):
        self.assertEqual(t2.to_sec("09:30"), 34200)
        self.assertEqual(t2.to_sec("09:30:15"), 34215)
        for bad in self.BAD:
            with self.assertRaises(ValueError, msg=repr(bad)):
                t2.to_sec(bad)

    def test_replay_and_view_reject_non_exact_ascii(self):
        r = t2.replay("full_transfer")
        for bad in self.BAD:
            with self.assertRaises(ValueError, msg=repr(bad)):
                t2.replay("full_transfer", approve_at=bad)
            with self.assertRaises(ValueError, msg=repr(bad)):
                t2.view(r, bad)


class TestApprovalWindowAndCli(Base):
    """Approval must fall between the impact (09:15) and the 13:00 shipment cutoff; wait takes none."""

    def test_approval_after_cutoff_is_rejected(self):
        for late in ("13:01", "13:00:01", "15:00", "23:59"):
            with self.assertRaises(ValueError, msg=late):
                t2.replay("express_replacement", approve_at=late)

    def test_approval_at_cutoff_is_allowed_and_misses_pickup(self):
        r = t2.replay("full_transfer", approve_at="13:00")
        self.assertTrue(r["outcome"]["pickup"]["missed"])
        self.assertEqual(r["outcome"]["cost"]["amount"], 0)
        self.assert_side(r["outcome"]["donor"], transferred=0, met=True)

    def test_cli_wait_with_explicit_approval_is_an_error(self):
        code, out, err = run_cli(["wait", "--approve-at", "09:30"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("wait", err)

    def test_cli_rejects_post_cutoff_approval(self):
        code, out, err = run_cli(["full_transfer", "--approve-at", "13:01"])
        self.assertEqual((code, out), (2, ""))
        self.assertIn("13:00", err)

    def test_cli_rejects_non_exact_times(self):
        for argv in (["full_transfer", "--approve-at", "09:30\n"], ["full_transfer", "--as-of", "09:14\n"],
                     ["full_transfer", "--as-of", "٠٩:١٤"]):
            code, out, _ = run_cli(argv)
            self.assertEqual((code, out), (2, ""), argv)

    def test_cli_all_applies_approval_to_moves_only(self):
        code, out, _ = run_cli(["all", "--approve-at", "09:35", "--summary"])
        self.assertEqual(code, 0)
        rows = {row["option"]: row for row in json.loads(out)}
        self.assertIsNone(rows["wait"]["approval"])
        for o in MOVES:
            self.assertEqual(rows[o]["approval"]["at"], "09:35", o)

    def test_cli_as_of_and_summary_are_mutually_exclusive(self):
        code, out, _ = run_cli(["full_transfer", "--as-of", "09:14", "--summary"])
        self.assertEqual((code, out), (2, ""))

    def test_cli_default_output_unchanged(self):
        code, out, _ = run_cli(["wait"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), t2.replay("wait"))


class TestUnaffectedInboundAccounting(Base):
    """Unaffected inbound counts the same way in the shortage and at the need-by checkpoint.

    It is credited only when the fixture gives evidence (inbound ``available_at``) that
    those parts are usable by need_by; otherwise it is not counted anywhere.
    """

    @staticmethod
    def partial_hold(available_at=None):
        def mutate(fx):
            fx["script"]["tier1_lot_confirmation"]["qty"] = 6  # 6 of 8 held, 2 unaffected
            if available_at is not None:
                fx["local"]["inbound"]["available_at"] = available_at
        return mutate

    def check_consistent(self, r):
        loc = r["outcome"]["local"]
        imp = first(r, "impact_derived")["payload"]
        credited = imp["unaffected_credited"]
        self.assertEqual(loc["unaffected_credited"], credited)
        self.assertEqual(imp["shortage"], max(0, loc["demand"] - loc["released_before"] - credited))
        self.assertEqual(loc["available_at_need_by"],
                         loc["released_before"] + credited + loc["received_by_need_by"])
        self.assertEqual(first(r, "need_by")["payload"]["available"], loc["available_at_need_by"])
        self.assertEqual(loc["short"], max(0, loc["demand"] - loc["available_at_need_by"]))

    def test_shipped_fixture_has_no_unaffected_quantity(self):
        for o, r in self.runs().items():
            imp = first(r, "impact_derived")["payload"]
            self.assertEqual((imp["unaffected_inbound"], imp["unaffected_credited"], imp["shortage"]), (0, 0, 8), o)
            self.check_consistent(r)

    def test_unaffected_without_evidence_is_not_credited(self):
        with patched_fixture(self.partial_hold()):
            runs = self.runs()
        for o, r in runs.items():
            imp = first(r, "impact_derived")["payload"]
            self.assertEqual((imp["unaffected_inbound"], imp["unaffected_credited"], imp["shortage"]), (2, 0, 8), o)
            self.check_consistent(r)
        self.assert_side(runs["full_transfer"]["outcome"]["local"], available_at_need_by=12, met=True, short=0)
        self.assert_side(runs["wait"]["outcome"]["local"], available_at_need_by=4, short=8)

    def test_unaffected_with_evidence_by_need_by_is_credited_everywhere(self):
        with patched_fixture(self.partial_hold("11:30")):
            runs = self.runs()
        for o, r in runs.items():
            imp = first(r, "impact_derived")["payload"]
            self.assertEqual((imp["unaffected_inbound"], imp["unaffected_credited"], imp["shortage"]), (2, 2, 6), o)
            self.check_consistent(r)
        self.assert_side(runs["full_transfer"]["outcome"]["local"], available_at_need_by=12, met=True, short=0)
        self.assert_side(runs["wait"]["outcome"]["local"], available_at_need_by=6, met=False, short=6)

    def test_unaffected_available_after_need_by_is_not_credited(self):
        with patched_fixture(self.partial_hold("12:30")):
            runs = self.runs()
        for o, r in runs.items():
            imp = first(r, "impact_derived")["payload"]
            self.assertEqual((imp["unaffected_credited"], imp["shortage"]), (0, 8), o)
            self.check_consistent(r)


class TestLineAStaysHealthy(unittest.TestCase):
    """The Tier 2 replay must not change Line A's healthy start or its no-fault run."""

    def test_line_a_unchanged_by_tier2_runs(self):
        before_state = lar.initial_state()
        before_run = lar.replay("no_fault")
        sha = fixture_hash()
        if t2 is not None:
            for o in OPTIONS:
                t2.replay(o)
        self.assertEqual(lar.initial_state(), before_state)
        self.assertEqual(lar.replay("no_fault"), before_run)
        self.assertEqual(fixture_hash(), sha)
        st = lar.initial_state()
        self.assertEqual({c: v["state"] for c, v in st["cells"].items()},
                         {"CELL-A": "RUNNING", "CELL-B": "RUNNING"})
        self.assertTrue(before_run["outcome"]["full_on_time"])
        self.assertEqual(lar.RUNS, ("no_fault", "recovery", "no_action"))


if __name__ == "__main__":
    unittest.main()

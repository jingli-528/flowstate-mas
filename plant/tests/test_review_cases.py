"""Checks for the gated follow-on review cases S3 and S4 (plant/review-cases.json).

Stdlib only. Each case is a static, hand-worked check on the base 08:00 snapshot
(plant/virtual-plant.json) without S1, S2 or the other case. Times are recomputed
here from durations, crew and windows; the stated values in the JSON must match.
No simulator, clock, broker or live integration is run or implied.

Run from the repo root:
    python3 -B -m unittest discover -s plant/tests -v
"""

import json
import unittest
from pathlib import Path

PLANT = Path(__file__).resolve().parents[1]


def load(name):
    with (PLANT / name).open(encoding="utf-8") as fh:
        return json.load(fh)


def to_min(hhmm):
    h, m = hhmm.split(":")[:2]
    return int(h) * 60 + int(m)


def fmt(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = load("virtual-plant.json")
        cls.c = load("review-cases.json")
        cls.cells = {c["id"]: c for c in cls.p["cells"]}
        cls.skus = {s["id"] for s in cls.p["skus"]}
        cls.components = {c["id"] for c in cls.p["components"]}
        cls.inv = {r["component"]: r for r in cls.p["inventory"]["records"]}
        cls.s2 = cls.p["scenarios"]["S2_inbound_delay"]
        cls.s3 = cls.c["scenarios"]["S3_receiving_failure"]
        cls.s4 = cls.c["scenarios"]["S4_roster_double_booking"]


class TestScopeGuard(Base):
    def test_still_two_cells_three_skus(self):
        g = self.c["scope_guard"]
        self.assertEqual(len(self.cells), g["assembly_cells"])
        self.assertEqual(g["assembly_cells"], 2)
        self.assertEqual(len(self.skus), g["released_skus"])
        self.assertEqual(g["released_skus"], 3)
        self.assertFalse(g["simultaneous_incidents"])
        self.assertIn("after S1", g["gate"])

    def test_cases_are_independent_and_new(self):
        base_ids = {s["id"] for s in self.p["scenarios"].values()}
        ids = [s["id"] for s in self.c["scenarios"].values()]
        self.assertEqual(len(ids), 2)
        self.assertFalse(base_ids & set(ids))
        for s in self.c["scenarios"].values():
            self.assertIn("Independent", s["kind"])
            self.assertEqual(s["trigger"]["at"], self.p["meta"]["snapshot_at"])

    def test_original_s1_s2_untouched(self):
        s1 = self.p["scenarios"]["S1_machine_down"]
        self.assertEqual((s1["ready"], s1["slack_min"], s1["approval_deadline"]), ("09:14", 6, "08:20"))
        self.assertEqual(self.s2["released_stock_check"]["short_by_min"], 44)

    def test_backlog_is_documented_not_built(self):
        scen_ids = {s["id"] for s in self.c["scenarios"].values()}
        bl = {b["id"]: b for b in self.c["backlog_not_built"]}
        self.assertEqual(set(bl), {"BL-SUPPLIER-CANCEL", "BL-OEM-REVISION-RELEASE"})
        for b in bl.values():
            self.assertTrue(b["status"].startswith("BACKLOG"))
            self.assertIn("not tested", b["status"])
            self.assertNotIn(b["id"], scen_ids)
        self.assertIn("approved alternate source", bl["BL-SUPPLIER-CANCEL"]["allowed_recovery"])
        self.assertIn("released stock transfer", bl["BL-SUPPLIER-CANCEL"]["allowed_recovery"])


class TestS3ReceivingFailure(Base):
    def test_references(self):
        self.assertIn(self.s3["component"], self.components)
        holds = {h["id"] for h in self.s3["holds"]}
        for c in self.s3["candidates"]:
            if c["hold"]:
                self.assertIn(c["hold"], holds, c["id"])
        for r in self.s3["stock_records"]:
            if r.get("hold"):
                self.assertIn(r["hold"], holds)

    def test_receiving_timeline_reaches_trigger(self):
        rt = self.s3["receiving_timeline"]
        end = to_min(rt["trailer_at_dock"]) + sum(s["min"] for s in rt["steps"])
        self.assertEqual(fmt(end), rt["rejected_at"])
        self.assertEqual(rt["rejected_at"], self.s3["trigger"]["at"])

    def test_stock_balances_and_delivered_is_not_available(self):
        wh = [r for r in self.s3["stock_records"] if r["location"] == "WH-SM"][0]
        base = self.inv[self.s3["component"]]
        for k in ("on_hand", "quarantine", "reserved", "available"):
            self.assertEqual(wh[k], base[k], k)  # same as base fixture
        open_holds = {h["id"] for h in self.s3["holds"] if h["status"] == "OPEN"}
        for r in self.s3["stock_records"]:
            self.assertEqual(r["quarantine"] + r["reserved"] + r["available"], r["on_hand"], r["location"])
            if r["quarantine"]:
                self.assertIn(r["hold"], open_holds)
        rec = [r for r in self.s3["stock_records"] if r["location"] == "REC-1"][0]
        self.assertEqual(rec["on_hand"], self.s3["trigger"]["qty"])
        self.assertEqual(rec["available"], 0)

    def test_naive_on_hand_check_is_wrong_available_is_short(self):
        recs = self.s3["stock_records"]
        d = {x["shipment"]: x for x in self.s3["demand"]}
        on_hand = sum(r["on_hand"] for r in recs)
        naive = self.s3["naive_on_hand_check"]
        self.assertEqual(on_hand, naive["on_hand_total"])
        self.assertEqual(on_hand - d["SHP-1020"]["premium_qty"] >= d["SHP-1120"]["premium_qty"], naive["result"])
        self.assertTrue(naive["result"])
        avail = sum(r["available"] for r in recs)
        chk = self.s3["available_check"]
        after = avail - d["SHP-1020"]["premium_qty"]
        self.assertEqual((avail, after), (chk["available"], chk["after_shp_1020"]))
        self.assertEqual(after >= d["SHP-1120"]["premium_qty"], chk["result"])
        self.assertFalse(chk["result"])
        self.assertEqual(d["SHP-1120"]["premium_qty"] - after, chk["short_qty"])
        self.assertEqual(chk["short_qty"], 8)

    def test_need_by_matches_s2_math(self):
        d = [x for x in self.s3["demand"] if x["shipment"] == "SHP-1120"][0]
        run_start = to_min(d["cutoff"]) - d["staging_min"] - d["premium_qty"] * d["effective_cycle_s"] // 60
        self.assertEqual(fmt(run_start), self.s3["run_start_latest"])
        need = run_start - d["kitting_min"]
        self.assertEqual(fmt(need), self.s3["released_needed_by"])
        self.assertEqual(self.s3["released_needed_by"], self.s2["blowers_released_needed_by"])

    def test_transfer_lead_and_latest_approval(self):
        lead = sum(s["min"] for s in self.s3["transfer_lead_steps"])
        self.assertEqual(lead, self.s3["transfer_lead_min"])
        latest = to_min(self.s3["released_needed_by"]) - lead
        self.assertEqual(fmt(latest), self.s3["transfer_approval_latest"])
        self.assertEqual(self.s3["inbound_dock_to_stock_min"], self.s2["dock_to_stock_min"])

    def failed_checks(self, c):
        s3 = self.s3
        holds = {h["id"]: h for h in s3["holds"]}
        need_by = to_min(s3["released_needed_by"])
        approval = to_min(s3["proposed_plan"]["approval_at"])
        if c["lead"] == "on_site":
            released = to_min(self.p["meta"]["snapshot_at"])
        elif c["lead"] == "transfer":
            released = approval + s3["transfer_lead_min"]
        else:  # inbound: ETA is a forecast; full dock-to-stock still applies
            released = to_min(c["eta"]) + s3["inbound_dock_to_stock_min"]
        ok = {
            "revision": c["revision"] == s3["required_revision"],
            "no_open_hold": c["hold"] is None or holds[c["hold"]]["status"] == "CLOSED",
            "qms_released": c["qms_status"] == "RELEASED",
            "source_qualified": c["source_ppap"] == "APPROVED",
            "timing": released <= need_by,
            "qty": c["qty"] >= s3["available_check"]["short_qty"],
        }
        self.assertEqual(list(ok), s3["candidate_checks"])
        return [k for k, v in ok.items() if not v]

    def test_candidate_checks_leave_exactly_one_transfer(self):
        passing = []
        for c in self.s3["candidates"]:
            failed = self.failed_checks(c)
            self.assertEqual(failed, c["expected_failed"], c["id"])
            if not failed:
                passing.append(c["id"])
        self.assertEqual(passing, [self.s3["proposed_plan"]["candidate"]])

    def test_closed_hold_does_not_block_open_hold_does(self):
        holds = {h["id"]: h for h in self.s3["holds"]}
        cands = {c["id"]: c for c in self.s3["candidates"]}
        self.assertEqual(holds[cands["C3"]["hold"]]["status"], "CLOSED")
        self.assertNotIn("no_open_hold", self.failed_checks(cands["C3"]))
        self.assertEqual(holds[cands["C1"]["hold"]]["status"], "OPEN")
        self.assertIn("no_open_hold", self.failed_checks(cands["C1"]))

    def test_every_check_type_rejects_someone(self):
        rejected = set()
        for c in self.s3["candidates"]:
            rejected.update(self.failed_checks(c))
        self.assertEqual(rejected, set(self.s3["candidate_checks"]))

    def test_proposed_plan_arithmetic(self):
        plan = self.s3["proposed_plan"]
        cand = {c["id"]: c for c in self.s3["candidates"]}[plan["candidate"]]
        released = to_min(plan["approval_at"]) + self.s3["transfer_lead_min"]
        self.assertEqual(fmt(released), plan["released_at"])
        self.assertEqual(to_min(self.s3["released_needed_by"]) - released, plan["slack_to_need_by_min"])
        self.assertLessEqual(to_min(plan["approval_at"]), to_min(self.s3["transfer_approval_latest"]))
        self.assertEqual(plan["transfer_qty"], self.s3["available_check"]["short_qty"])
        self.assertLessEqual(plan["transfer_qty"], cand["qty"])
        after = self.s3["available_check"]["available"] + plan["transfer_qty"]
        self.assertEqual(after, plan["wh_sm_available_after"])
        demand = sum(d["premium_qty"] for d in self.s3["demand"])
        self.assertEqual(after - demand, plan["margin_after_both_shipments"])
        self.assertIn("Proposed only", plan["status"])
        self.assertTrue(any("Materials manager" in a for a in self.s3["approvals_required"]))


class TestS4RosterDoubleBooking(Base):
    DAY_START = to_min("08:00")

    def windows(self, base_crew, presences):
        """Minute-by-minute crew >= minimum, presences = [(start, end, delta)] half-open."""
        end = to_min(self.s4["shift_end"])
        ok = {}
        for m in range(self.DAY_START, end):
            crew = base_crew + sum(d for s, e, d in presences if s <= m < e)
            ok[m] = crew >= self.s4["min_crew_per_cell"]
        return ok

    def run_cell(self, cell_id, ok):
        """Schedule blocks in order; a unit (one module or one changeover) needs crew for its whole span."""
        cell = self.s4["cells"][cell_id]
        cycle = self.cells[cell_id]["effective_cycle_s"] // 60
        co_table = self.p["changeovers"][cell_id]
        t, last = self.DAY_START, {}
        for blk in cell["blocks"]:
            if blk["kind"] == "run":
                self.assertIn(blk["sku"], self.skus)
                units = [cycle] * blk["qty"]
            else:
                units = [co_table[f'{blk["from"]}->{blk["to"]}']]
            for dur in units:
                while not all(ok.get(m, False) for m in range(t, t + dur)):
                    t += 1
                self.first_start.setdefault((cell_id, blk["shipment"]), t)
                t += dur
            last[blk["shipment"]] = t
        return last

    def evaluate(self, loan):
        a = self.s4["cells"]["CELL-A"]
        b = self.s4["cells"]["CELL-B"]
        end = to_min(self.s4["shift_end"])
        self.first_start = {}  # (cell, shipment) -> first unit start, filled by run_cell
        a_pres = [(to_min(self.s4["trigger"]["returns_at"]), end, 1)]
        b_pres = []
        if loan:
            a_pres.append((to_min(loan["arrive_a"]), to_min(loan["leave_a"]), 1))
            b_pres.append((to_min(loan["leave_b"]), to_min(loan["b_resume"]), -1))
        a_last = self.run_cell("CELL-A", self.windows(a["crew_present_at_snapshot"], a_pres))
        b_last = self.run_cell("CELL-B", self.windows(b["crew_present_at_snapshot"], b_pres))
        out = {}
        for sh in self.s4["shipments"]:
            ready = max(a_last[sh["id"]], b_last[sh["id"]]) + self.s4["staging_min"]
            out[sh["id"]] = {"ready": fmt(ready), "slack_min": to_min(sh["cutoff"]) - ready,
                             "met": ready <= to_min(sh["cutoff"])}
        return out, b_last

    def test_equipment_healthy_and_shipments_match_base(self):
        self.assertEqual(set(self.s4["equipment_state"]) - {"note"}, set(self.cells))
        for cid in self.cells:
            self.assertEqual(self.s4["equipment_state"][cid], "HEALTHY")
        base_ship = {s["id"]: s for s in self.p["shipments"]}
        self.assertEqual(self.s4["shipments"][0]["cutoff"], base_ship["SHP-0920"]["cutoff"])
        self.assertEqual(len(self.s4["shipments"]), 2)
        self.assertEqual(self.s4["min_crew_per_cell"], self.p["labor"]["per_cell_operators"])

    def test_staffing_gap_is_real(self):
        a = self.s4["cells"]["CELL-A"]
        self.assertLess(a["crew_present_at_snapshot"], self.s4["min_crew_per_cell"])
        self.assertGreaterEqual(a["vent_certified_present"], self.s4["vent_certified_required_for_premium"])
        self.assertFalse(self.s4["trigger"]["training_movable"])

    def test_exactly_one_qualified_donor(self):
        vacant = self.s4["cells"]["CELL-A"]["vacant_station_after_rebalance"]
        eligible = [o["id"] for o in self.s4["operator_candidates"]
                    if o["home_cell"] == "CELL-B" and o["cell_a_qualification"] == "CURRENT"
                    and vacant in o["cell_a_stations"]]
        self.assertEqual(eligible, [self.s4["selected_operator"]])
        sel = {o["id"]: o for o in self.s4["operator_candidates"]}[self.s4["selected_operator"]]
        # Loaning a non-vent operator leaves Cell B's 2 vent-certified operators at home.
        self.assertFalse(sel["vent_certified"])
        b = self.s4["cells"]["CELL-B"]
        self.assertLess(b["crew_present_at_snapshot"] - 1, self.s4["min_crew_per_cell"])  # B must pause
        self.assertEqual(self.s4["cells"]["CELL-A"]["crew_present_at_snapshot"] + 1, self.s4["min_crew_per_cell"])

    def test_loan_window_from_remaining_run_time_and_cutoffs(self):
        w = self.s4["loan_window"]
        h = self.s4["handover_min"]
        stg = self.s4["staging_min"]
        cut = {s["id"]: to_min(s["cutoff"]) for s in self.s4["shipments"]}
        _, b_last = self.evaluate(None)
        self.assertEqual(fmt(b_last["SHP-0920"]), w["leave_b_earliest"])
        self.assertEqual(w["leave_b_earliest"], self.s4["cells"]["CELL-B"]["safe_pause_at"])
        a_run = 12 * self.cells["CELL-A"]["effective_cycle_s"] // 60
        self.assertEqual(fmt(cut["SHP-0920"] - stg - a_run), w["a_start_latest"])
        self.assertEqual(fmt(to_min(w["a_start_latest"]) - h), w["leave_b_latest"])
        b_rem = b_last["SHP-1020"] - b_last["SHP-0920"]
        self.assertEqual(b_rem, self.s4["cells"]["CELL-B"]["remaining_after_pause_min"])
        self.assertEqual(fmt(cut["SHP-1020"] - stg - b_rem), w["b_resume_latest"])
        self.assertEqual(fmt(to_min(w["b_resume_latest"]) - h), w["leave_a_latest"])
        self.assertEqual(to_min(w["b_resume_latest"]) - to_min(w["leave_b_earliest"]), w["away_from_b_max_min"])
        self.assertEqual(h + a_run + h, w["away_from_b_min_min"])

    def test_options_match_hand_worked_results(self):
        for opt in self.s4["options"]:
            got, _ = self.evaluate(opt["loan"])
            self.assertEqual(got, opt["expected"], opt["id"])
            self.assertEqual(all(v["met"] for v in got.values()), opt["full_recovery"], opt["id"])

    def test_story_baseline_short_overlong(self):
        opts = {o["id"]: o for o in self.s4["options"]}
        base = opts["S4-BASELINE"]["expected"]
        self.assertFalse(base["SHP-0920"]["met"])  # baseline misses the first deadline
        self.assertTrue(all(v["met"] for v in opts["S4-LOAN-SHORT"]["expected"].values()))
        over = opts["S4-LOAN-OVERLONG"]
        self.assertTrue(over["expected"]["SHP-0920"]["met"])
        self.assertFalse(over["expected"]["SHP-1020"]["met"])
        self.assertFalse(over["full_recovery"])
        self.assertEqual(self.s4["recommendation"], "S4-LOAN-SHORT")

    def test_loans_respect_handover_safe_pause_and_window(self):
        w = self.s4["loan_window"]
        h = self.s4["handover_min"]
        for opt in self.s4["options"]:
            loan = opt["loan"]
            if not loan:
                continue
            self.assertEqual(loan["operator"], self.s4["selected_operator"])
            self.assertEqual(to_min(loan["arrive_a"]) - to_min(loan["leave_b"]), h)
            self.assertEqual(to_min(loan["b_resume"]) - to_min(loan["leave_a"]), h)
            self.assertGreaterEqual(to_min(loan["leave_b"]), to_min(w["leave_b_earliest"]))
            self.assertLessEqual(to_min(loan["leave_b"]), to_min(w["leave_b_latest"]))
            away = to_min(loan["b_resume"]) - to_min(loan["leave_b"])
            self.assertEqual(away, opt["away_from_b_min"])
            inside = away <= w["away_from_b_max_min"]
            self.assertEqual(inside, opt["full_recovery"], opt["id"])

    def test_materials_assumption_reconciles_with_base_inventory(self):
        """Both premium batches (24) are covered without held or inbound parts."""
        ma = self.s4["materials_assumption"]
        bom = {r["component"]: r["qty"] for r in self.p["bom"]["SKU-LH-PREM"]}
        batches = {b["shipment"]: b for b in ma["premium_batches"]}
        a_blocks = [b for b in self.s4["cells"]["CELL-A"]["blocks"] if b.get("sku") == "SKU-LH-PREM"]
        self.assertEqual({b["shipment"]: b["qty"] for b in a_blocks},
                         {k: v["qty"] for k, v in batches.items()})
        self.assertEqual(sum(b["qty"] for b in a_blocks), ma["premium_units_total"])
        self.assertEqual(ma["premium_units_total"], 24)

        # SHP-0920: already issued to Cell A (outside on_hand); 2 WIP + 10 kits, no hold in S4.
        b09 = batches["SHP-0920"]
        wip = {w["id"]: w for w in self.p["wip"]}
        issued = sum(wip[w]["qty"] for w in b09["from_wip"]) + wip[b09["from_kits"]]["qty"]
        self.assertEqual(issued, b09["qty"])
        self.assertEqual(b09["draws_on_wh_sm_available"], 0)
        self.assertIn("issued to Cell A", self.p["inventory"]["excluded"])

        # SHP-1020: drawn from WH-SM available only; base snapshot has exactly 12 released blowers.
        b10 = batches["SHP-1020"]
        blw = self.inv[ma["binding_component"]]
        rec = ma["blower_reconciliation"]
        for k, base_k in (("wh_sm_on_hand", "on_hand"), ("quarantine_on_hold", "quarantine"),
                          ("available", "available"), ("hold", "hold")):
            self.assertEqual(rec[k], blw[base_k], k)
        self.assertEqual(blw["reserved"], 0)
        self.assertEqual(rec["available"], 12)
        need_from_stock = sum(b["draws_on_wh_sm_available"] for b in batches.values())
        self.assertEqual(need_from_stock, b10["qty"])
        # The full 24 would NOT fit in released stock: issued material is what makes it work.
        self.assertGreater(ma["premium_units_total"] * bom[ma["binding_component"]], rec["available"])
        self.assertEqual(rec["kitted_for_shp_1020"], need_from_stock * bom[ma["binding_component"]])
        self.assertEqual(rec["available"] - rec["kitted_for_shp_1020"], rec["margin_after"])
        self.assertEqual(rec["margin_after"], 0)
        after = rec["wh_sm_after_kitting"]
        self.assertEqual(after["on_hand"], rec["wh_sm_on_hand"] - rec["kitted_for_shp_1020"])
        self.assertEqual(after["quarantine"], rec["quarantine_on_hold"])  # held units stay put, uncounted
        self.assertEqual(after["quarantine"] + after["reserved"] + after["available"], after["on_hand"])
        self.assertEqual(after["available"], 0)
        # Every premium BOM component fits in base available (premium kits for SHP-1020 are unreserved).
        for comp, per in bom.items():
            self.assertLessEqual(need_from_stock * per, self.inv[comp]["available"], comp)
        # Nothing held or inbound is counted.
        nc = " ".join(ma["not_counted"])
        self.assertIn(blw["hold"], nc)
        self.assertIn("inbound", nc)

        # Kits are released and ready before Cell A could start the SHP-1020 batch in any option.
        ready = to_min(b10["kit_release_at"]) + b10["kitting_min"]
        self.assertEqual(fmt(ready), b10["kits_ready_at"])
        self.assertEqual(b10["kit_release_at"], self.p["meta"]["snapshot_at"])
        for opt in self.s4["options"]:
            self.evaluate(opt["loan"])
            self.assertLessEqual(ready, self.first_start[("CELL-A", "SHP-1020")], opt["id"])

    def test_staging_never_overlaps_and_cutoffs_fixed(self):
        sc = self.s4["staging_and_cutoffs"]
        self.assertTrue(sc["cutoffs_fixed"])
        self.assertEqual(sc["dock_lanes"], self.p["scope"]["dock_lanes"] if "scope" in self.p else 1)
        self.assertEqual(sc["dock_lanes"], 1)
        self.assertEqual(sc["dock_lane"], {s["id"]: s for s in self.p["shipments"]}["SHP-0920"]["dock_lane"])
        cut = {s["id"]: to_min(s["cutoff"]) for s in self.s4["shipments"]}
        stg = self.s4["staging_min"]
        earliest_1020_staging = None
        for opt in self.s4["options"]:
            got, _ = self.evaluate(opt["loan"])
            s09 = to_min(got["SHP-0920"]["ready"]) - stg
            s10 = to_min(got["SHP-1020"]["ready"]) - stg
            self.assertLessEqual(s09 + stg, s10, opt["id"])            # windows disjoint
            self.assertGreaterEqual(s10, cut["SHP-0920"], opt["id"])  # lane free after 09:20 departure
            earliest_1020_staging = s10 if earliest_1020_staging is None else min(earliest_1020_staging, s10)
        self.assertEqual(fmt(earliest_1020_staging), "09:58")
        self.assertIn("09:58", sc["overlap_rule"])

    def test_control_boundary(self):
        cb = self.s4["control_boundary"]
        self.assertEqual(cb["plc_writes"], [])
        self.assertEqual(cb["flowstate_action"], "Recommendation only")
        roles = " ".join(cb["approvals_required"])
        self.assertIn("Production supervisor", roles)
        self.assertIn("Materials manager", roles)
        self.assertEqual(len(cb["approvals_required"]), 2)
        self.assertFalse(self.p["systems"][-1]["equipment_control"])


if __name__ == "__main__":
    unittest.main()

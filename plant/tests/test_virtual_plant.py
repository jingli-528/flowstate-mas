"""Checks for the review-stage virtual plant snapshot (plant/virtual-plant.json).

Stdlib only. These tests read a static JSON file and check counts, references,
qualification, physical quantities and hand-worked time math. They do not run a
simulator, broker, clock or any live integration.

Run from the repo root:
    python3 -m unittest discover -s plant/tests -v
"""

import json
import math
import unittest
from collections import Counter
from pathlib import Path

FIXTURE = Path(__file__).resolve().parents[1] / "virtual-plant.json"


def load():
    with FIXTURE.open(encoding="utf-8") as fh:
        return json.load(fh)


def to_min(hhmm):
    h, m = hhmm.split(":")[:2]
    return int(h) * 60 + int(m)


def to_sec(hhmmss):
    h, m, s = hhmmss.split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


def fmt(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = load()
        cls.skus = {s["id"]: s for s in cls.p["skus"]}
        cls.components = {c["id"]: c for c in cls.p["components"]}
        cls.cells = {c["id"]: c for c in cls.p["cells"]}
        cls.fixtures = {f["id"]: f for f in cls.p["fixtures"]}
        cls.routings = {r["id"]: r for r in cls.p["routings"]}
        cls.inv = {r["component"]: r for r in cls.p["inventory"]["records"]}
        cls.slots = cls.p["sequence_slots"]
        cls.shipments = {s["id"]: s for s in cls.p["shipments"]}
        cls.systems = {s["id"]: s for s in cls.p["systems"]}
        cls.topics = {t["topic"]: t for t in cls.p["uns"]["topics"]}
        cls.s1 = cls.p["scenarios"]["S1_machine_down"]
        cls.s2 = cls.p["scenarios"]["S2_inbound_delay"]


class TestScope(Base):
    def test_slice_counts(self):
        sc = self.p["scope"]
        self.assertEqual(len(self.cells), 2)
        self.assertEqual(sc["assembly_cells"], 2)
        released = [s for s in self.skus.values() if s["released"]]
        self.assertEqual(len(released), 3)
        self.assertEqual(sc["released_skus"], 3)
        self.assertEqual(len(self.p["oem"]), 1)
        self.assertEqual(len(self.p["dock_lanes"]), 1)
        self.assertEqual(sc["side"], "LH")
        self.assertEqual(sc["modules_per_slot"], 1)

    def test_one_module_per_slot(self):
        nums = [s["slot"] for s in self.slots]
        self.assertEqual(sorted(nums), list(range(1, 37)))
        self.assertEqual(len(set(s["oem_seq"] for s in self.slots)), 36)
        for s in self.slots:
            self.assertIsInstance(s["sku"], str)  # exactly one module SKU per slot


class TestReferentialIntegrity(Base):
    def test_bom(self):
        self.assertEqual(set(self.p["bom"]), set(self.skus))
        for sku, lines in self.p["bom"].items():
            for line in lines:
                self.assertIn(line["component"], self.components, sku)
                self.assertGreater(line["qty"], 0)

    def test_routings_and_fixtures(self):
        for r in self.routings.values():
            self.assertIn(r["sku"], self.skus)
            self.assertIn(r["cell"], self.cells)
            for fx in r["fixtures"]:
                self.assertIn(fx, self.fixtures)
                self.assertEqual(self.fixtures[fx]["cell"], r["cell"], r["id"])
        for c in self.cells.values():
            self.assertIn(c["eol_fixture"], self.fixtures)

    def test_inventory_components(self):
        self.assertEqual(set(self.inv), set(self.components))

    def test_slots_shipments_racks(self):
        pool = set(self.p["racks"]["pool"])
        lanes = {d["id"]: d for d in self.p["dock_lanes"]}
        trailers = {t["id"]: t for t in self.p["trailers"]}
        oems = {o["id"] for o in self.p["oem"]}
        for s in self.slots:
            self.assertIn(s["sku"], self.skus)
            self.assertIn(s["rack"], pool)
        for sh in self.shipments.values():
            self.assertIn(sh["oem"], oems)
            self.assertIn(sh["dock_lane"], lanes)
            self.assertIn(sh["trailer"], trailers)
            for rk in sh["racks_in_load_order"]:
                self.assertIn(rk, pool)

    def test_wip_and_allocation(self):
        slot_nums = {s["slot"] for s in self.slots}
        for w in self.p["wip"]:
            self.assertIn(w["cell"], self.cells)
            self.assertIn(w["sku"], self.skus)
            self.assertEqual(len(w["slots"]), w["qty"])
            for n in w["slots"]:
                self.assertIn(n, slot_nums)
        for comp in self.s1["proposed_allocation"]["components"]:
            self.assertIn(comp, self.components)

    def test_systems_topics_ids(self):
        root = self.p["uns"]["root"]
        self.assertEqual(root, self.p["plant"]["uns_root"])
        for t in self.topics.values():
            self.assertTrue(t["topic"].startswith(root + "/"), t["topic"])
            self.assertIn(t["owner"], self.systems)
        for rule in self.p["conflict_priority"]:
            self.assertIn(rule["owner"], self.systems)
        for m in self.p["id_map"]:
            self.assertIn(m["cell"], self.cells)
            self.assertIn(m["uns_topic"], self.topics)
        for ev in self.p["uns"]["event_examples"]["events"]:
            self.assertIn(ev["topic"], self.topics)


class TestSequenceAndRacks(Base):
    def test_sku_counts(self):
        counts = Counter(s["sku"] for s in self.slots)
        self.assertEqual(counts, Counter(self.s1["sku_counts"]))
        self.assertEqual(set(counts.values()), {12})

    def test_status_counts(self):
        counts = Counter(s["status_at_snapshot"] for s in self.slots)
        self.assertEqual(counts, Counter(self.s1["status_counts_at_snapshot"]))
        by_status = {
            "QUALITY_RELEASED": "SKU-LH-HEAT",
            "SCHEDULED_CELL_B": "SKU-LH-BASE",
            "BLOCKED_CELL_A": "SKU-LH-PREM",
        }
        for s in self.slots:
            self.assertEqual(s["sku"], by_status[s["status_at_snapshot"]], s["slot"])
            if s["status_at_snapshot"] == "QUALITY_RELEASED":
                self.assertTrue(s["serial"])
                self.assertIsNone(s["proposed_cell"])
            else:
                self.assertIsNone(s["serial"])
                self.assertEqual(s["proposed_cell"], "CELL-B")
        serials = [s["serial"] for s in self.slots if s["serial"]]
        self.assertEqual(len(serials), len(set(serials)))

    def test_rack_positions_follow_original_order(self):
        cap = self.p["racks"]["type"]["positions"]
        sh = self.shipments["SHP-0920"]
        order = sh["racks_in_load_order"]
        for s in self.slots:
            expected_rack = order[(s["slot"] - 1) // cap]
            expected_pos = (s["slot"] - 1) % cap + 1
            self.assertEqual(s["rack"], expected_rack, s["slot"])
            self.assertEqual(s["position"], expected_pos, s["slot"])
        used = Counter(s["rack"] for s in self.slots)
        self.assertTrue(all(n <= cap for n in used.values()))
        pairs = [(s["rack"], s["position"]) for s in self.slots]
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_finite_rack_lane_trailer_capacity(self):
        sh = self.shipments["SHP-0920"]
        cap = self.p["racks"]["type"]["positions"]
        racks_needed = math.ceil(len(self.slots) / cap)
        self.assertEqual(len(sh["racks_in_load_order"]), racks_needed)
        lane = {d["id"]: d for d in self.p["dock_lanes"]}[sh["dock_lane"]]
        trailer = {t["id"]: t for t in self.p["trailers"]}[sh["trailer"]]
        self.assertLessEqual(racks_needed, lane["capacity_racks"])
        self.assertLessEqual(racks_needed, trailer["capacity_racks"])
        self.assertLessEqual(len(self.p["racks"]["pool"]), self.p["racks"]["rack_fill_zone_capacity"])


class TestQualificationAndChangeover(Base):
    def test_cell_b_qualified_for_premium_with_adapter(self):
        rt = [r for r in self.routings.values() if r["cell"] == "CELL-B" and r["sku"] == "SKU-LH-PREM"]
        self.assertEqual(len(rt), 1)
        rt = rt[0]
        self.assertEqual(rt["qualification"], "qualified")
        self.assertIn("FX-VENT-ADP-B", rt["fixtures"])
        adapter = self.fixtures["FX-VENT-ADP-B"]
        self.assertEqual(adapter["mounts_on"], self.cells["CELL-B"]["eol_fixture"])
        self.assertIn("vent_blower", adapter["adds_tests"])
        self.assertGreaterEqual(self.cells["CELL-B"]["vent_certified_operators"], rt["vent_certified_required"])

    def test_eol_fixtures_are_distinct(self):
        a = self.fixtures[self.cells["CELL-A"]["eol_fixture"]]
        b = self.fixtures[self.cells["CELL-B"]["eol_fixture"]]
        self.assertNotEqual(a["id"], b["id"])
        self.assertIn("vent_blower", a["tests"])
        self.assertNotIn("vent_blower", b["tests"])  # B needs the adapter

    def test_every_sku_has_a_qualified_routing_on_each_cell(self):
        for cell in self.cells:
            for sku in self.skus:
                ok = [r for r in self.routings.values()
                      if r["cell"] == cell and r["sku"] == sku and r["qualification"] == "qualified"]
                self.assertEqual(len(ok), 1, (cell, sku))

    def test_changeover_breakdown(self):
        co = self.p["changeovers"]
        total = sum(step["min"] for step in co["CELL-B_to_PREM_breakdown_min"])
        self.assertEqual(total, co["CELL-B"]["BASE->PREM"])
        self.assertEqual(total, 10)


class TestInventory(Base):
    def test_balances(self):
        for comp, r in self.inv.items():
            for k in ("on_hand", "quarantine", "reserved", "available"):
                self.assertGreaterEqual(r[k], 0, (comp, k))
            self.assertEqual(r["quarantine"] + r["reserved"] + r["available"], r["on_hand"], comp)
            if r["quarantine"]:
                self.assertTrue(r.get("hold"), comp)

    def test_blower_balance(self):
        b = self.inv["CMP-BLOWER-VENT"]
        self.assertEqual((b["on_hand"], b["quarantine"], b["reserved"], b["available"]), (16, 4, 0, 12))
        # Held units are not also counted as reserved.
        self.assertEqual(b["on_hand"] - b["quarantine"], 12)

    def test_allocation_covers_premium_bom_within_available(self):
        n_prem = sum(1 for s in self.slots if s["sku"] == "SKU-LH-PREM")
        alloc = self.s1["proposed_allocation"]
        self.assertEqual(len(alloc["slots"]), n_prem)
        prem_slots = sorted(s["slot"] for s in self.slots if s["sku"] == "SKU-LH-PREM")
        self.assertEqual(sorted(alloc["slots"]), prem_slots)
        need = {l["component"]: l["qty"] * n_prem for l in self.p["bom"]["SKU-LH-PREM"]}
        self.assertEqual(need, alloc["components"])
        margins = {}
        for comp, qty in need.items():
            avail = self.inv[comp]["available"]
            self.assertLessEqual(qty, avail, comp)
            margins[comp] = avail - qty
        self.assertEqual(min(margins, key=margins.get), self.s1["binding_component"])
        self.assertEqual(margins["CMP-BLOWER-VENT"], 0)

    def test_wip_not_counted_or_transferred(self):
        covered = []
        for w in self.p["wip"]:
            self.assertFalse(w["counted_toward_shipment"], w["id"])
            self.assertFalse(w["transfer_assumed"], w["id"])
            covered += w["slots"]
        prem_slots = sorted(s["slot"] for s in self.slots if s["sku"] == "SKU-LH-PREM")
        self.assertEqual(sorted(covered), prem_slots)


class TestScenarioS1(Base):
    def test_timeline_is_contiguous_and_consistent(self):
        tl = self.s1["cell_b_timeline"]
        self.assertEqual(tl[0]["start"], self.s1["trigger"]["at"])
        for prev, nxt in zip(tl, tl[1:]):
            self.assertEqual(prev["end"], nxt["start"])
        cycle_s = self.cells["CELL-B"]["effective_cycle_s"]
        for blk in tl:
            dur = to_min(blk["end"]) - to_min(blk["start"])
            if blk["kind"] == "run":
                self.assertEqual(dur * 60, blk["qty"] * cycle_s, blk["block"])
            elif blk["kind"] == "changeover":
                self.assertEqual(dur, self.p["changeovers"]["CELL-B"][f'{blk["from"]}->{blk["to"]}'])
            elif blk["kind"] == "staging":
                self.assertEqual(dur, self.s1["staging_min"])

    def test_key_times(self):
        tl = {b["block"]: b for b in self.s1["cell_b_timeline"]}
        base = tl["Base run for SHP-0920"]
        prem = tl["Premium run for SHP-0920"]
        self.assertEqual(base["end"], "08:30")
        self.assertEqual(prem["start"], "08:40")
        self.assertEqual(prem["end"], "09:04")
        ready = to_min(prem["end"]) + self.s1["staging_min"]
        self.assertEqual(fmt(ready), self.s1["ready"])
        self.assertEqual(self.s1["ready"], "09:14")
        sh = self.shipments[self.s1["shipment"]]
        self.assertEqual(sh["cutoff"], self.s1["cutoff"])
        slack = to_min(sh["cutoff"]) - ready
        self.assertEqual(slack, self.s1["slack_min"])
        self.assertEqual(slack, 6)
        transit = self.p["oem"][0]["transit_min"]
        self.assertEqual(fmt(to_min(sh["cutoff"]) + transit), sh["oem_arrival"])

    def test_quantities_built_match_slots(self):
        built = Counter()
        for blk in self.s1["cell_b_timeline"]:
            if blk["kind"] == "run":
                built[blk["sku"]] += blk["qty"]
        released = sum(1 for s in self.slots if s["status_at_snapshot"] == "QUALITY_RELEASED")
        self.assertEqual(built["SKU-LH-BASE"] + built["SKU-LH-PREM"] + released, len(self.slots))

    def test_approval_deadline(self):
        prem_start = to_min("08:40")
        k = self.s1["kitting"]
        latest_kitting = prem_start - k["kitting_min"]
        self.assertEqual(fmt(latest_kitting), k["kitting_start_latest"])
        self.assertEqual(self.s1["approval_deadline"], k["kitting_start_latest"])
        self.assertLessEqual(latest_kitting - to_min(self.s1["trigger"]["at"]), 20)

    def test_cell_a_not_assumed_back(self):
        self.assertFalse(self.s1["trigger"]["cell_a_available_by_cutoff"])
        self.assertEqual(self.cells["CELL-A"]["status_at_snapshot"], "DOWN")

    def test_plus_seven_minutes_misses_cutoff_without_partial_ship(self):
        sens = self.s1["sensitivity"]
        ready = to_min(self.s1["ready"]) + sens["added_setup_or_quality_min"]
        self.assertEqual(fmt(ready), sens["ready"])
        self.assertEqual(to_min(self.s1["cutoff"]) - ready, sens["slack_min"])
        self.assertEqual(sens["slack_min"], -1)
        self.assertFalse(sens["automatic_partial_shipment"])
        racks_with_premium = {s["rack"] for s in self.slots if s["sku"] == "SKU-LH-PREM"}
        complete_without_premium = [r for r in self.shipments["SHP-0920"]["racks_in_load_order"]
                                    if r not in racks_with_premium]
        self.assertEqual(len(complete_without_premium), sens["complete_racks_without_premium"])

    def test_single_cell_capacity_gap_is_flagged(self):
        per_hour_b = 3600 // self.cells["CELL-B"]["effective_cycle_s"]
        self.assertLess(per_hour_b, self.p["oem"][0]["line_rate_jph"])
        self.assertEqual(3600 // self.p["oem"][0]["takt_s"], self.p["oem"][0]["line_rate_jph"])


class TestScenarioS2(Base):
    def test_dock_to_stock(self):
        total = sum(s["min"] for s in self.s2["dock_to_stock_steps"])
        self.assertEqual(total, self.s2["dock_to_stock_min"])
        inbound = self.s2["inbound"]
        self.assertEqual(fmt(to_min(inbound["tms_eta_original"]) + total), self.s2["wms_released_original"])
        self.assertEqual(fmt(to_min(inbound["tms_eta_revised"]) + total), self.s2["wms_released_revised"])

    def test_need_by_times(self):
        d = [x for x in self.s2["demand"] if x["shipment"] == "SHP-1120"][0]
        run_min = d["premium_qty"] * d["effective_cycle_s"] // 60
        run_start = to_min(d["cutoff"]) - d["staging_min"] - run_min
        self.assertEqual(fmt(run_start), self.s2["run_start_latest"])
        need_by = run_start - d["kitting_min"]
        self.assertEqual(fmt(need_by), self.s2["blowers_released_needed_by"])

    def test_eta_is_not_released_stock(self):
        eta = to_min(self.s2["inbound"]["tms_eta_revised"])
        naive = eta <= to_min(self.s2["run_start_latest"])
        self.assertEqual(naive, self.s2["naive_eta_check"]["result"])
        self.assertTrue(naive)
        released = to_min(self.s2["wms_released_revised"])
        need_by = to_min(self.s2["blowers_released_needed_by"])
        self.assertEqual(released <= need_by, self.s2["released_stock_check"]["result"])
        self.assertFalse(released <= need_by)
        self.assertEqual(released - need_by, self.s2["released_stock_check"]["short_by_min"])
        self.assertTrue(to_min(self.s2["wms_released_original"]) <= need_by)

    def test_available_stock_covers_only_one_premium_shipment(self):
        self.assertEqual(self.s2["available_at_snapshot"], self.inv["CMP-BLOWER-VENT"]["available"])
        first = self.s2["demand"][0]
        self.assertEqual(first["premium_qty"], self.s2["available_at_snapshot"])


class TestEventsAndControlBoundary(Base):
    def verdicts(self):
        uns = self.p["uns"]
        now = to_sec(uns["event_examples"]["evaluated_at"])
        skew = uns["clock_skew_tolerance_s"]
        seen_keys, last_seq, out = set(), {}, {}
        for ev in uns["event_examples"]["events"]:
            key = (ev["producer"], ev["topic"])
            ts = to_sec(ev["source_ts"])
            if ev["idempotency_key"] in seen_keys:
                v = "REJECT_DUPLICATE"
            elif ts - now > skew:
                v = "REJECT_CLOCK_SKEW"
            elif key in last_seq and ev["seq"] <= last_seq[key]:
                v = "REJECT_OUT_OF_ORDER"
            elif now - ts > self.topics[ev["topic"]]["max_age_s"]:
                v = "REJECT_STALE"
            elif ev["quality"] != "GOOD":
                v = "ACCEPT_UNCERTAIN"
            else:
                v = "ACCEPT"
            seen_keys.add(ev["idempotency_key"])
            if v.startswith("ACCEPT"):
                last_seq[key] = ev["seq"]
            out[ev["id"]] = v
        return out

    def test_event_rules_match_expected(self):
        got = self.verdicts()
        for ev in self.p["uns"]["event_examples"]["events"]:
            self.assertEqual(got[ev["id"]], ev["expected"], ev["id"])
        self.assertEqual(
            set(got.values()),
            {"ACCEPT", "REJECT_DUPLICATE", "REJECT_OUT_OF_ORDER", "REJECT_STALE",
             "ACCEPT_UNCERTAIN", "REJECT_CLOCK_SKEW"},
        )

    def test_flowstate_has_no_equipment_control(self):
        fs = self.systems["FLOWSTATE"]
        self.assertFalse(fs["equipment_control"])
        self.assertEqual(fs["writes_at_review_stage"], [])
        for t in self.topics.values():
            if t["owner"] == "FLOWSTATE" or t["producer"] == "FLOWSTATE":
                self.assertNotIn("/assembly/", t["topic"])
                for word in ("cmd", "command", "write", "setpoint"):
                    self.assertNotIn(word, t["topic"])
            if t["owner"] == "OT":
                self.assertTrue(t["producer"].startswith("EDGE"), t["topic"])

    def test_uns_is_not_a_system_of_record(self):
        self.assertEqual(self.systems["UNS"]["system_of_record_for"], [])
        self.assertEqual([r["rank"] for r in self.p["conflict_priority"]],
                         list(range(1, len(self.p["conflict_priority"]) + 1)))


class TestCommercial(Base):
    def test_shipment_value(self):
        price = {k: v["illustrative_unit_price_usd"] for k, v in self.skus.items()}
        total = sum(price[s["sku"]] for s in self.slots)
        prem = sum(price[s["sku"]] for s in self.slots if s["sku"] == "SKU-LH-PREM")
        c = self.p["commercial"]
        self.assertEqual(total, c["shp_0920_value_usd"])
        self.assertEqual(prem, c["premium_value_usd"])
        self.assertIn("Illustrative", c["label"])

    def test_changeover_labor(self):
        lab = self.p["commercial"]["s1_changeover_labor"]
        rate = {r["id"]: r["usd"] for r in self.p["commercial"]["rate_card"]}[lab["rate_id"]]
        self.assertAlmostEqual(lab["people"] * lab["minutes"] / 60 * rate, lab["usd"], places=2)
        self.assertEqual(lab["people"], self.cells["CELL-B"]["crew_operators"] + 2)


if __name__ == "__main__":
    unittest.main()

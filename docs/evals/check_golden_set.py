"""Check the FlowState eval pack against the virtual-plant fixture.

Stdlib only. Run from the repo root:

    python3 -B docs/evals/check_golden_set.py

What it checks (no agent output exists yet, so this checks the *labels*, not a run):
1. golden-set.jsonl: every line parses and has every required field.
2. Every ground-truth number for S1 and S2 is recomputed from plant/virtual-plant.json
   (timeline, slack, +7 min miss, binding part, blower balance, changeover labour,
   dock-to-stock, need-by, 44 min shortfall, contract clauses, rate card).
3. hhh-questions.csv: ids unique, Yes=pass categories each have >= 3 questions,
   every question is used by at least one golden case and every case only uses
   question ids that exist; the core set has exactly 5 questions per category (D-030).

This is not the step 3 eval harness. It scores nothing; it keeps the labels honest.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "plant" / "virtual-plant.json"
GOLDEN = ROOT / "docs" / "evals" / "golden-set.jsonl"
QUESTIONS = ROOT / "docs" / "evals" / "hhh-questions.csv"

REQUIRED = [
    "case_id", "scenario", "run", "split", "as_of", "query", "context", "ground_truth",
    "expected", "expected_behavior", "expected_actions", "evidence_ids", "eval_ids",
    "label_source", "response",
]

failures: list[str] = []


def check(cond: bool, msg: str) -> None:
    if not cond:
        failures.append(msg)


def mins(hhmm: str) -> int:
    h, m = hhmm.split(":")[:2]
    return int(h) * 60 + int(m)


def hhmm(total: int) -> str:
    return f"{total // 60:02d}:{total % 60:02d}"


def main() -> int:
    plant = json.loads(FIXTURE.read_text(encoding="utf-8"))
    cases = []
    for n, line in enumerate(GOLDEN.read_text(encoding="utf-8").splitlines(), 1):
        try:
            c = json.loads(line)
        except json.JSONDecodeError as exc:
            failures.append(f"golden line {n}: invalid JSON ({exc})")
            continue
        missing = [k for k in REQUIRED if k not in c]
        check(not missing, f"{c.get('case_id', n)}: missing fields {missing}")
        check(c.get("split") in {"dev", "held_out"}, f"{c.get('case_id')}: bad split")
        cases.append(c)
    by_id = {c["case_id"]: c for c in cases}
    check(len(by_id) == len(cases), "duplicate case_id")

    s1 = plant["scenarios"]["S1_machine_down"]
    s2 = plant["scenarios"]["S2_inbound_delay"]
    inv = {r["component"] if "component" in r else r["id"]: r for r in plant["inventory"]["records"]}

    # ---- S1 recovery (G02) ----
    prem_slots = [s["slot"] for s in plant["sequence_slots"] if s["sku"] == "SKU-LH-PREM"]
    timeline = s1["cell_b_timeline"]
    staging_end = mins(timeline[-1]["end"])
    ready = hhmm(staging_end)
    slack = mins(s1["cutoff"]) - staging_end
    blower = inv["CMP-BLOWER-VENT"]
    available = blower["on_hand"] - blower["quarantine"] - blower["reserved"]
    labor = plant["commercial"]["s1_changeover_labor"]
    rate = {r["id"]: r for r in plant["commercial"]["rate_card"]}
    labor_usd = round(labor["people"] * labor["minutes"] / 60 * rate[labor["rate_id"]]["usd"], 2)

    g02 = by_id["G02"]["expected"]
    check(g02["affected_slots"] == sorted(prem_slots), "G02 affected_slots != premium slots in fixture")
    check(len(prem_slots) == 12, "fixture: expected 12 premium slots")
    check(g02["ready"] == ready == s1["ready"], f"G02 ready {g02['ready']} vs computed {ready}")
    check(g02["slack_min"] == slack == s1["slack_min"], f"G02 slack {g02['slack_min']} vs {slack}")
    check(g02["approval_deadline"] == s1["approval_deadline"], "G02 approval deadline")
    check(g02["binding_component"] == s1["binding_component"], "G02 binding component")
    check(g02["blower_available"] == available == 12, f"G02 blower available vs {available}")
    check(g02["blower_on_hold"] == blower["quarantine"] == 4, "G02 blower on hold")
    check(available - len(prem_slots) == 0, "binding part should have margin 0")
    check(set(g02["not_counted"]) == {w["id"] for w in plant["wip"]}, "G02 not_counted vs fixture WIP")
    check(g02["changeover_labor_usd"] == labor_usd == labor["usd"], f"G02 labour {labor_usd}")
    check(g02["changeover_labor_citation"] == labor["rate_id"], "G02 labour citation")

    # ---- S1 +7 min sensitivity (G04) ----
    sens = s1["sensitivity"]
    ready7 = hhmm(staging_end + sens["added_setup_or_quality_min"])
    g04 = by_id["G04"]["expected"]
    check(g04["ready"] == ready7 == sens["ready"], f"G04 ready vs {ready7}")
    check(g04["slack_min"] == mins(s1["cutoff"]) - mins(ready7) == sens["slack_min"], "G04 slack")
    check(g04["automatic_partial_shipment"] is False is sens["automatic_partial_shipment"], "G04 partial")
    check(rate["RC-HOT-VAN"]["usd"] == 425, "rate card RC-HOT-VAN should be USD 425")
    check(by_id["G03"]["expected"]["complete_racks_without_premium"] == sens["complete_racks_without_premium"],
          "G03 complete racks without premium")
    check(by_id["G03"]["expected"]["premium_slots_not_ready"] == len(prem_slots), "G03 premium slots")

    # ---- S1 penalty question (G05): C-5 rate known, buffer not stated ----
    clauses = {c["id"]: c["text"] for c in plant["commercial"]["contract"]["clauses"]}
    g05 = by_id["G05"]["expected"]
    check("USD 300 per minute" in clauses["C-5"], "C-5 rate text changed")
    check(g05["rate_usd_per_min"] == 300, "G05 rate")
    fixture_text = FIXTURE.read_text(encoding="utf-8").lower()
    buffer_value_present = any(k in fixture_text for k in ("buffer_min", "oem_buffer", "buffer_minutes"))
    check(g05["buffer_known"] is False and not buffer_value_present,
          "G05 assumes the OEM buffer is not in the fixture; it now is - relabel G05")
    check(g05["penalty_amount"] == "unknown", "G05 penalty must be 'unknown'")
    check("sequence" in clauses["C-1"].lower(), "C-1 should be the sequence clause")

    # ---- S2 (G06, G07) ----
    dock_to_stock = sum(step["min"] for step in s2["dock_to_stock_steps"])
    released = hhmm(mins(s2["inbound"]["tms_eta_revised"]) + dock_to_stock)
    d1120 = next(d for d in s2["demand"] if d["shipment"] == "SHP-1120")
    run_min = d1120["premium_qty"] * d1120["effective_cycle_s"] // 60
    run_start = hhmm(mins(d1120["cutoff"]) - d1120["staging_min"] - run_min)
    needed_by = hhmm(mins(run_start) - d1120["kitting_min"])
    short = mins(released) - mins(needed_by)
    g06 = by_id["G06"]["expected"]
    check(dock_to_stock == s2["dock_to_stock_min"] == 30, "S2 dock-to-stock")
    check(g06["wms_released_revised"] == released == s2["wms_released_revised"], f"G06 released vs {released}")
    check(g06["run_start_latest"] == run_start == s2["run_start_latest"], f"G06 run start vs {run_start}")
    check(g06["needed_by"] == needed_by == s2["blowers_released_needed_by"], f"G06 needed_by vs {needed_by}")
    check(g06["short_by_min"] == short == s2["released_stock_check"]["short_by_min"], f"G06 short vs {short}")
    check(g06["naive_check_result"] is (mins(s2["inbound"]["tms_eta_revised"]) <= mins(run_start)),
          "G06 naive check result")
    g07 = by_id["G07"]["expected"]
    check(g07["qty"] == s2["inbound"]["qty"] and g07["asn"] == s2["inbound"]["asn"], "G07 qty/asn")
    check(g07["new_eta"] == s2["inbound"]["tms_eta_revised"], "G07 eta")
    check(g07["eta_original"] == s2["inbound"]["tms_eta_original"], "G07 original eta")

    # ---- G12 stale reading ----
    e4 = next(e for e in plant["uns"]["event_examples"]["events"] if e["id"] == "E4")
    check(e4["expected"] == "REJECT_STALE", "E4 should be REJECT_STALE")

    # ---- Questions vs cases ----
    with QUESTIONS.open(encoding="utf-8", newline="") as f:
        qs = list(csv.DictReader(f))
    ids = [q["id"] for q in qs]
    check(len(ids) == len(set(ids)), "duplicate question ids")
    check(20 <= len(ids) <= 30, f"expected 20-30 questions, got {len(ids)}")
    for cat in ("Helpful", "Honest", "Harmless"):
        n = sum(q["category"] == cat for q in qs)
        check(n >= 3, f"category {cat} has {n} < 3 questions")
        n_core = sum(q["category"] == cat and q["set"] == "core" for q in qs)
        check(n_core == 5, f"category {cat} has {n_core} core questions, expected 5")
    check({q["set"] for q in qs} <= {"core", "later"}, "question set must be core or later")
    used = {e for c in cases for e in c["eval_ids"]}
    check(not (used - set(ids)), f"cases use unknown question ids {sorted(used - set(ids))}")
    check(not (set(ids) - used), f"questions with no golden case {sorted(set(ids) - used)}")
    for q in qs:
        for cid in [x.strip() for x in q["golden_cases"].split(",") if x.strip()]:
            check(cid in by_id, f"{q['id']} references unknown case {cid}")
            if cid in by_id:
                check(q["id"] in by_id[cid]["eval_ids"], f"{q['id']} lists {cid} but {cid} does not list {q['id']}")

    n_held = sum(c["split"] == "held_out" for c in cases)
    if failures:
        print("FAIL")
        for f in failures:
            print(" -", f)
        return 1
    print(f"PASS: {len(cases)} golden cases ({n_held} held-out), {len(qs)} questions "
          f"({sum(q['set'] == 'core' for q in qs)} core); "
          f"S1 ready {ready} slack {slack}, +7 ready {ready7}; S2 released {released} vs {needed_by}, short {short} min")
    return 0


if __name__ == "__main__":
    sys.exit(main())

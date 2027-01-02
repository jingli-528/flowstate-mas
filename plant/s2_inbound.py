"""S2 replay: the blower trailer is late (deterministic, standard library only).

    python3 -B -m plant.s2_inbound s2_delayed

Two paths from the same 08:00 state, both with Cell A running (S1 never happens here):
``s2_on_time``, where ASN-IN-55120 arrives 08:30 as planned, and ``s2_delayed``, where it arrives 10:40.

What is modelled: the 12 premium seats of SHP-1120 and the one part that gates them,
CMP-BLOWER-VENT. SHP-1120's other seats, and Cell A's work before this run, are not in the fixture
and are not modelled. The run therefore starts at its latest safe minute, or later if parts are late.

Everything is computed from the fixture's inputs. Its stored answers (released 11:10, needed by
10:26, short 44) are never read here; the tests compare against them.
"""

from __future__ import annotations

import json
import sys

from plant import shared_world as sw

WORLD = "FS_virtual_plant_S2"
SCENARIO = "S2_inbound_delay"
PATHS = ("s2_on_time", "s2_delayed")
MESSAGE_AT = "08:00"


def inputs(vp: dict) -> dict:
    """S2's inputs only, without the stored answers or the revised ETA (that is news, not a record)."""
    s = vp["scenarios"][SCENARIO]
    return {"id": s["id"], "component": s["component"],
            "inbound": {k: s["inbound"][k] for k in ("asn", "supplier", "qty", "tms_eta_original")},
            "dock_to_stock_steps": [dict(x) for x in s["dock_to_stock_steps"]],
            "demand": [{k: d[k] for k in ("shipment", "premium_qty", "cell", "cutoff", "staging_min",
                                          "effective_cycle_s", "kitting_min") if k in d} for d in s["demand"]]}


def model(s2: dict, stock: dict) -> dict:
    """Demand, stock left for it and the dates that follow from the cutoff. ``stock``: component -> balances."""
    gated = [d for d in s2["demand"] if "cutoff" in d]
    if len(gated) != 1:
        raise ValueError("S2 needs exactly one shipment with a cutoff")
    d, st = gated[0], stock[s2["component"]]
    earlier = [x for x in s2["demand"][:s2["demand"].index(d)]]  # shipments listed first take stock first
    left = st["available"] - sum(x["premium_qty"] for x in earlier)
    run = sw._ceil_div(d["premium_qty"] * d["effective_cycle_s"], 60)
    start = sw.to_min(d["cutoff"]) - d["staging_min"] - run
    return {"asn": s2["inbound"]["asn"], "supplier": s2["inbound"]["supplier"].split(" ")[0],
            "component": s2["component"], "inbound_qty": s2["inbound"]["qty"],
            "eta_planned": s2["inbound"]["tms_eta_original"], "steps": s2["dock_to_stock_steps"],
            "dock_to_stock_min": sum(x["min"] for x in s2["dock_to_stock_steps"]), "shipment": d["shipment"],
            "need": d["premium_qty"], "cell": d["cell"], "cutoff": sw.to_min(d["cutoff"]), "run_min": run,
            "cycle_s": d["effective_cycle_s"], "staging_min": d["staging_min"], "kitting_min": d["kitting_min"],
            "run_start_latest": start, "needed_by": start - d["kitting_min"], "stock_left": left,
            "on_hold": st["quarantine"], "earlier": {x["shipment"]: x["premium_qty"] for x in earlier}}


def project(m: dict, arrival: int) -> dict:
    """Minutes for every step when the trailer reaches the gate at ``arrival``."""
    gap = max(0, m["need"] - m["stock_left"])
    if gap > m["inbound_qty"]:
        raise ValueError("the inbound load does not cover the need")
    released = arrival + m["dock_to_stock_min"]
    kitting = max(m["needed_by"], released) if gap else m["needed_by"]
    start = kitting + m["kitting_min"]
    ready = start + m["run_min"] + m["staging_min"]
    built = min(m["need"], max(0, (m["cutoff"] - start) * 60 // m["cycle_s"]))
    return {"arrival": arrival, "released": released, "kitting": kitting, "run_start": start,
            "run_end": start + m["run_min"], "ready": ready, "slack_min": m["cutoff"] - ready,
            "short_by_min": max(0, released - m["needed_by"]) if gap else 0, "built_by_cutoff": built,
            "unbuilt_at_cutoff": m["need"] - built, "cutoff_met": ready <= m["cutoff"]}


def timeline(m: dict, arrival: int) -> list:
    """What physically happens, in time order."""
    p, out, t = project(m, arrival), [], arrival
    part, ship, qty = m["component"], m["shipment"], m["need"]

    def add(at, type_, subject, source, **payload):
        out.append({"t": sw.fmt(at), "type": type_, "subject": subject, "source": source, "payload": payload})
    add(t, "arrived", m["asn"], "TMS", qty=m["inbound_qty"], component=part, usable=False)
    for i, step in enumerate(m["steps"]):
        t += step["min"]
        last = i == len(m["steps"]) - 1
        add(t, "released_to_stock" if last else "receiving_step", m["asn"], "WMS", step=step["step"], usable=last)
    add(p["kitting"], "kitting_started", ship, "MES", kits=qty)
    add(p["run_start"], "line_started", m["cell"], "MES", shipment=ship, qty=qty)
    add(p["run_end"], "line_completed", m["cell"], "MES", shipment=ship, qty=qty)
    add(m["cutoff"], "cutoff", ship, "SIM_CLOCK", built=p["built_by_cutoff"], unbuilt=p["unbuilt_at_cutoff"],
        staged=p["cutoff_met"])
    add(p["ready"], "staged", ship, "WMS", qty=qty)
    rank = {"staged": 0, "cutoff": 2}
    return sorted(out, key=lambda e: (sw.to_min(e["t"]), rank.get(e["type"], 1)))


def replay(path: str) -> dict:
    if path not in PATHS:
        raise ValueError(f"S2 path must be one of {PATHS}")
    vp = sw._load_vp()
    m = model(inputs(vp), {r["component"]: r for r in vp["inventory"]["records"]})
    raw = vp["scenarios"][SCENARIO]["inbound"]
    late = path == "s2_delayed"
    arrival = sw.to_min(raw["tms_eta_revised"] if late else raw["tms_eta_original"])
    events = timeline(m, arrival)
    if late:
        events.insert(0, {"t": MESSAGE_AT, "type": "carrier_message", "subject": m["asn"], "source": "CARRIER",
                          "payload": {"message_id": "MSG-S2-01"}})
    for e in events:
        e["id"] = f"E{e['t'].replace(':', '')}-{e['type']}-{e['subject']}"
    p = project(m, arrival)
    return {"world": WORLD, "path": path, "synthetic": True, "start": vp["meta"]["snapshot_at"],
            "events": events, "writes": [], "outcome": {
                "shipment": m["shipment"], "qty": m["need"], "cutoff": sw.fmt(m["cutoff"]),
                "ready_at": sw.fmt(p["ready"]), "slack_min": p["slack_min"], "cutoff_met": p["cutoff_met"],
                "released_at": sw.fmt(p["released"]), "needed_by": sw.fmt(m["needed_by"]),
                "short_by_min": p["short_by_min"], "built_by_cutoff": p["built_by_cutoff"],
                "unbuilt_at_cutoff": p["unbuilt_at_cutoff"]}}


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in PATHS:
        sys.exit(f"usage: python3 -B -m plant.s2_inbound {{{'|'.join(PATHS)}}}")
    print(json.dumps(replay(sys.argv[1]), indent=1))

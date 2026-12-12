"""Line A replay: deterministic S1 (Cell A down) simulation on the review fixture.

Scope (Jing, Discord, 2026-12-12; docs/virtual-plant.md sections 6 and 6a):
one stdlib-only, time-stepped, event-driven replay of S1 on the 2-cell, 3-SKU
fixture, starting from a healthy, paused 08:00 state. Runs: ``no_fault``,
``recovery`` (explicit human approval) and ``no_action``, plus an
``extra_delay_min`` sensitivity branch of ``recovery``. Nothing else: no S2/S3/S4,
UI, broker, agents, LLM, solver, costing or network. The fixture file is only
ever read, never written.

Provenance: what is read from plant/virtual-plant.json
------------------------------------------------------
Inputs (authoritative records and master data):
  - sequence_slots: slot, oem_seq, sku, rack, position, serial, planned_cell
    (MES routing), and status_at_snapshot only to recognise QUALITY_RELEASED
    (an MES fact from before 08:00). Every other status maps to SCHEDULED.
  - shipments[0]: id, dock_lane, cutoff (dock cutoff template), slot_range, edi_refs.
  - cells (crew, vent-certified crew, PLC), routings (qualification, fixtures,
    effective_cycle_s, vent_certified_required), fixtures, changeovers, bom,
    inventory.records (on_hand/quarantine/reserved/available/hold), wip (QMS
    hold script), id_map (PLC and asset topics), commercial (clause and rate
    card IDs for the human options).
  - scenarios.S1_machine_down: ONLY the script inputs trigger.at, trigger.cell,
    trigger.asset, trigger.cmms_work_order and the process lead times
    staging_min and kitting.kitting_min. cells[].maintenance_estimate gives the
    CMMS estimate text.
Answer key, never read: S1 status_counts, cell_b_timeline, ready, slack_min,
approval_deadline, proposed_allocation, binding_component, sensitivity,
not_assumed; slot proposed_cell; BLOCKED_* / SCHEDULED_CELL_B status labels;
cells[].status_at_snapshot. The tests compare the replay's computed results
against these.

Simulated assumptions (not in the fixture; see SIM_ASSUMPTIONS)
---------------------------------------------------------------
Listed in ``SIM_ASSUMPTIONS`` below and kept deliberately small.
"""

from __future__ import annotations

import argparse
import copy
import heapq
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

FIXTURE_PATH = Path(__file__).resolve().parent / "virtual-plant.json"
SCENARIO = "S1_machine_down"
RUNS = ("no_fault", "recovery", "no_action")
START = "08:00"
ALLOWED_WRITE_SYSTEMS = frozenset({"MES", "WMS"})  # never PLC/OT, QMS or the EDI 866
RELEASED = "QUALITY_RELEASED"
SCHEDULED = "SCHEDULED"
MAX_EXTRA_DELAY_MIN = 120

SIM_ASSUMPTIONS = {
    "order_version": "The confirmed EDI order for SHP-0920 is version 1 (the fixture has no version field).",
    "load_order": "Racks load in order of their first OEM slot (RK-101 first), as the 866 sequence implies.",
    "cell_setup_at_0800": "A cell with released slots is set up for the SKU of its last released slot; "
                          "otherwise for the SKU of its first scheduled slot.",
    "kits_at_0800": "Every slot already scheduled on a cell has its kit issued lineside at 08:00 "
                    "(issued stock is outside on_hand). Re-routed slots need new kits from WH-SM.",
    "batching": "A cell builds its MES queue in slot order; re-routed work is appended after existing work.",
    "fault_script": "Fault at 08:00: PLC cell DOWN (seq 1) and nutrunner FAULT (seq 2), ingested at once; "
                    "QMS holds the interrupted Cell A WIP at +2 min; CMMS work order at +3 min, "
                    "ingested at +8 min (5 min CMMS sync lag).",
    "no_restart": "Cell A does not restart during the replay: the CMMS estimate is unconfirmed and "
                  "never overrides a PLC DOWN (conflict rule 1).",
    "approval": "The human approval is scripted at --approve-at; it covers the MES re-route, the MES kit "
                "release and the WMS reservation as one approval.",
    "kitting": "Kitting starts on approval and takes kitting_min; WMS goods issue is not simulated, "
               "so the reservation stays on the stock record.",
    "staging": "Staging (rack scan, move to the lane, trailer scan) starts when every slot is quality "
               "released and takes staging_min.",
    "extra_delay": "extra_delay_min is added to the first changeover onto re-routed work (setup or "
                   "first-off quality delay); it is not known when the plan is made.",
    "departure": "Actual trailer departure is not simulated; it stays null in the outcome.",
}

EVENT_TYPES = frozenset({
    "ot_state", "qms_hold", "cmms_workorder", "incident_opened", "impact_derived",
    "recommendation", "approval", "write", "kitting_started", "kitting_done",
    "changeover_started", "changeover_done", "module_released", "gate_blocked",
    "staging_started", "shipment_ready", "dock_cutoff",
})

_TIME_RE = re.compile(r"^(\d{2}):(\d{2})(?::(\d{2}))?$")


# --------------------------------------------------------------------------- time

def to_sec(t: str) -> int:
    m = _TIME_RE.match(t) if isinstance(t, str) else None
    if not m:
        raise ValueError(f"time must be HH:MM or HH:MM:SS, got {t!r}")
    h, mi, s = int(m[1]), int(m[2]), int(m[3] or 0)
    if h > 23 or mi > 59 or s > 59:
        raise ValueError(f"invalid time {t!r}")
    return h * 3600 + mi * 60 + s


def fmt(sec: int) -> str:
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}" if s == 0 else f"{h:02d}:{m:02d}:{s:02d}"


# --------------------------------------------------------------------------- fixture

def _load_fixture() -> dict:
    """Fresh parse on every call, so no caller can mutate a shared copy."""
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def _short(sku: str) -> str:
    return sku.rsplit("-", 1)[1]  # SKU-LH-PREM -> PREM


class _Master:
    """Read-only master data and the whitelisted S1 script inputs."""

    def __init__(self, fx: dict):
        self.cells = {c["id"]: c for c in fx["cells"]}
        self.routings = {(r["sku"], r["cell"]): r for r in fx["routings"]}
        self.fixtures = {f["id"]: f for f in fx["fixtures"]}
        self.changeovers = fx["changeovers"]
        self.bom = fx["bom"]
        self.component_order = [c["id"] for c in fx["components"]]
        self.wip = fx["wip"]
        self.commercial = fx["commercial"]
        self.shipment = fx["shipments"][0]
        topics = {m["asset"]: m["uns_topic"] for m in fx["id_map"]}
        self.state_topic = {cid: topics[c["plc"]] for cid, c in self.cells.items()}
        self.asset_topic = topics
        s1 = fx["scenarios"][SCENARIO]
        trig = s1["trigger"]
        self.trigger = {"at": trig["at"], "cell": trig["cell"], "asset": trig["asset"],
                        "cmms_work_order": trig["cmms_work_order"]}
        self.staging_s = s1["staging_min"] * 60
        self.kitting_s = s1["kitting"]["kitting_min"] * 60
        est = self.cells[trig["cell"]].get("maintenance_estimate") or ""
        self.cmms_estimate = est.split(" ", 1)[0] if est else None

    def changeover_s(self, cell: str, frm: str, to: str) -> int:
        if frm == to:
            return 0
        return self.changeovers[cell][f"{_short(frm)}->{_short(to)}"] * 60

    def cycle_s(self, sku: str, cell: str) -> int:
        return self.routings[(sku, cell)]["effective_cycle_s"]

    def routing_gate(self, sku: str, cell: str):
        """Return (ok, reason): qualified routing, crew and fixtures on the cell."""
        r = self.routings.get((sku, cell))
        if r is None or r["qualification"] != "qualified":
            return False, f"no qualified routing for {sku} on {cell}"
        c = self.cells[cell]
        if c["vent_certified_operators"] < r["vent_certified_required"]:
            return False, f"{cell} lacks vent-certified operators for {r['id']}"
        for fid in r["fixtures"]:
            f = self.fixtures.get(fid)
            if f is None or f["cell"] != cell:
                return False, f"fixture {fid} not at {cell}"
        return True, r["id"]

    def clause(self, topic: str) -> str:
        return next(c["id"] for c in self.commercial["contract"]["clauses"] if c["topic"] == topic)


# --------------------------------------------------------------------------- state

def _initial_state(fx: dict) -> dict:
    m = _Master(fx)
    shp = m.shipment
    lo, hi = shp["slot_range"]
    raw = sorted((s for s in fx["sequence_slots"] if lo <= s["slot"] <= hi), key=lambda s: s["slot"])
    slots = [{
        "slot": s["slot"], "oem_seq": s["oem_seq"], "sku": s["sku"], "rack": s["rack"],
        "position": s["position"],
        "status": RELEASED if s["status_at_snapshot"] == RELEASED else SCHEDULED,
        "serial": s["serial"] if s["status_at_snapshot"] == RELEASED else None,
        "cell": s["planned_cell"],
    } for s in raw]
    cells = {}
    for cid in sorted(m.cells):
        mine = [s for s in slots if s["cell"] == cid]
        done = [s for s in mine if s["status"] == RELEASED]
        todo = [s for s in mine if s["status"] != RELEASED]
        setup = done[-1]["sku"] if done else (todo[0]["sku"] if todo else None)
        cells[cid] = {"state": "RUNNING", "setup": setup, "plc": m.cells[cid]["plc"],
                      "state_topic": m.state_topic[cid]}
    sku_mix = {}
    for s in slots:
        sku_mix[s["sku"]] = sku_mix.get(s["sku"], 0) + 1
    inventory = {r["component"]: {"on_hand": r["on_hand"], "quarantine": r["quarantine"],
                                  "reserved": r["reserved"], "available": r["available"],
                                  "hold": r.get("hold")}
                 for r in fx["inventory"]["records"]}
    return {
        "clock": START,
        "paused": True,
        "incidents": [],
        "writes": [],
        "cells": cells,
        "slots": slots,
        "order": {"shipment": shp["id"], "version": 1, "oem": shp["oem"], "qty": len(slots),
                  "oem_seq": [s["oem_seq"] for s in slots], "sku_mix": sku_mix,
                  "edi_refs": dict(shp["edi_refs"])},
        "dock_cutoff_template": {"lane": shp["dock_lane"], "cutoff": shp["cutoff"]},
        "inventory": inventory,
    }


def initial_state() -> dict:
    """Healthy, paused 08:00 state; a fresh copy on every call."""
    return _initial_state(_load_fixture())


def _load_order(slots: list) -> list:
    racks = []
    for s in sorted(slots, key=lambda s: s["slot"]):
        if s["rack"] not in racks:
            racks.append(s["rack"])
    return racks


# --------------------------------------------------------------------------- impact

def derive_impact(state: dict, event: dict):
    """OT DOWN on a cell -> MES slots routed there, not released -> EDI order -> WMS racks.

    Pure and rule-based. Returns None for any event that isn't a cell fault.
    """
    if event.get("type") != "ot_state":
        return None
    payload = event.get("payload") or {}
    cell = payload.get("cell")
    if payload.get("state") != "DOWN" or cell not in state["cells"]:
        return None
    c = state["cells"][cell]
    if event.get("topic") != c["state_topic"] or event.get("source") != c["plc"]:
        raise ValueError(f"fault event topic/source do not belong to {cell}")
    order = state["order"]
    in_order = set(order["oem_seq"])
    shp_slots = [s for s in state["slots"] if s["oem_seq"] in in_order]
    hit = sorted((s for s in shp_slots if s["cell"] == cell and s["status"] != RELEASED),
                 key=lambda s: s["slot"])
    hit_racks = {s["rack"] for s in hit}
    all_racks = _load_order(shp_slots)
    racks = [r for r in all_racks if r in hit_racks]
    refs = [f"OT:{event['source']}:{event['topic']}:DOWN@{event['t']}"]
    refs += [f"MES:slot/{s['slot']}:cell={s['cell']}:status={s['status']}" for s in hit]
    refs.append(f"EDI:862/866:{order['shipment']}:v{order['version']}:qty={order['qty']}")
    refs += [f"WMS:rack/{r}:shipment={order['shipment']}" for r in racks]
    return {
        "cell": cell,
        "shipment": order["shipment"] if hit else None,
        "slots": [s["slot"] for s in hit],
        "racks": racks,
        "complete_racks": len(all_racks) - len(hit_racks),
        "record_refs": refs,
    }


# --------------------------------------------------------------------------- planning

def _project_cell(m: _Master, state: dict, cid: str, now: int, extra_slots=()):
    """Projected (end_existing, start_extra, end_extra) for a cell's queue plus extra work."""
    cell = state["cells"][cid]
    setup, t = cell["setup"], now
    queue = sorted((s for s in state["slots"] if s["cell"] == cid and s["status"] != RELEASED),
                   key=lambda s: s["slot"])
    for s in queue:
        t += m.changeover_s(cid, setup, s["sku"]) + m.cycle_s(s["sku"], cid)
        setup = s["sku"]
    end_existing, start_extra, t2 = t, None, t
    for s in extra_slots:
        t2 += m.changeover_s(cid, setup, s["sku"])
        setup = s["sku"]
        if start_extra is None:
            start_extra = t2
        t2 += m.cycle_s(s["sku"], cid)
    return end_existing, start_extra, t2


def _plan_recovery(m: _Master, state: dict, impact: dict, now: int):
    """Deterministic re-route plan for the impacted slots; None if nothing is feasible."""
    by_slot = {s["slot"]: s for s in state["slots"]}
    hit = [by_slot[n] for n in impact["slots"]]
    if not hit:
        return None
    skus = sorted({s["sku"] for s in hit})
    best = None
    for cid in sorted(state["cells"]):
        if cid == impact["cell"] or state["cells"][cid]["state"] != "RUNNING":
            continue
        gates = [m.routing_gate(sku, cid) for sku in skus]
        if not all(ok for ok, _ in gates):
            continue
        _, start, end = _project_cell(m, state, cid, now, hit)
        if best is None or end < best["end"]:
            best = {"cell": cid, "start": start, "end": end, "routings": [r for _, r in gates]}
    if best is None:
        return None
    # Material gate: only WMS 'available' counts; quarantine is never usable.
    need = {}
    for s in hit:
        for line in m.bom[s["sku"]]:
            need[line["component"]] = need.get(line["component"], 0) + line["qty"]
    need = {c: need[c] for c in m.component_order if c in need}
    inv = state["inventory"]
    check = {c: {"need": q, "available": inv[c]["available"], "margin": inv[c]["available"] - q}
             for c, q in need.items()}
    binding = min(check, key=lambda c: (check[c]["margin"], m.component_order.index(c)))
    deadline = best["start"] - m.kitting_s
    if check[binding]["margin"] < 0 or deadline < now:
        return None
    # Shipment readiness: every other running cell's remaining work, plus the re-routed work.
    finish = best["end"]
    for cid in sorted(state["cells"]):
        if cid not in (impact["cell"], best["cell"]) and state["cells"][cid]["state"] == "RUNNING":
            finish = max(finish, _project_cell(m, state, cid, now)[0])
    ready = finish + m.staging_s
    cutoff = to_sec(state["dock_cutoff_template"]["cutoff"])
    return {
        "id": "REC-0001",
        "kind": "reroute_to_qualified_cell",
        "from_cell": impact["cell"],
        "to_cell": best["cell"],
        "routings": best["routings"],
        "slots": [s["slot"] for s in hit],
        "allocation": need,
        "material_check": check,
        "binding_component": binding,
        "approval_deadline": fmt(deadline),
        "projected": {"run_start": fmt(best["start"]), "run_end": fmt(best["end"]),
                      "ready": fmt(ready), "slack_min": (cutoff - ready) // 60},
        "writes_proposed": [
            {"system": "MES", "action": "route_slots"},
            {"system": "WMS", "action": "reserve"},
            {"system": "MES", "action": "release_kit_orders"},
        ],
        "requires_approval": True,
    }


# --------------------------------------------------------------------------- events

@dataclass(frozen=True)
class Event:
    t: int
    seq: int
    ingest_t: int
    type: str
    source: str
    payload: dict = field(default_factory=dict)
    topic: str | None = None

    def __post_init__(self):
        if self.type not in EVENT_TYPES:
            raise ValueError(f"unknown event type {self.type!r}")
        if self.ingest_t < self.t:
            raise ValueError("an event cannot be ingested before it happens")
        if self.seq < 1:
            raise ValueError("seq must be positive")

    def to_dict(self) -> dict:
        d = {"t": fmt(self.t), "seq": self.seq, "ingest_t": fmt(self.ingest_t),
             "type": self.type, "source": self.source}
        if self.topic is not None:
            d["topic"] = self.topic
        d["payload"] = copy.deepcopy(self.payload)
        return d


_APPLY, _DELIVER = 0, 1


class _Sim:
    def __init__(self, fx: dict, run: str, approve_at: int | None, extra_delay_s: int):
        self.m = _Master(fx)
        self.run = run
        self.approve_at = approve_at
        self.extra_delay_s = extra_delay_s
        self.state = _initial_state(fx)
        self.initial_inventory = copy.deepcopy(self.state["inventory"])
        self.slots = {s["slot"]: s for s in self.state["slots"]}
        self.clock = to_sec(START)
        self.seq = 0
        self.heap = []
        self.log = []
        self.incident = None
        self.approval = None
        self.writes = []
        self.rerouted = set()
        self.extra_pending = extra_delay_s > 0
        self.ready_at = None
        self.cells = {}
        for cid, c in self.state["cells"].items():
            queue = sorted(n for n, s in self.slots.items() if s["cell"] == cid and s["status"] != RELEASED)
            self.cells[cid] = {"busy": False, "reported": c["state"], "queue": queue}
        # kits[(cell, slot)] = {"held": bool}; scheduled slots are kitted lineside (assumption).
        self.kits = {(s["cell"], n): {"held": False} for n, s in self.slots.items() if s["status"] != RELEASED}
        self.serial_prefix, self.serial_n = self._serial_base()

    # ---- helpers
    def _serial_base(self):
        serials = sorted(s["serial"] for s in self.slots.values() if s["serial"])
        prefix = serials[-1].rsplit("-", 1)[0] if serials else "SN"
        return prefix, len(serials)

    def emit(self, t, type_, source, payload=None, *, ingest_t=None, topic=None):
        if t < self.clock:
            raise AssertionError("cannot schedule an event in the past")
        self.seq += 1
        ev = Event(t, self.seq, t if ingest_t is None else ingest_t, type_, source, payload or {}, topic)
        heapq.heappush(self.heap, (ev.t, _APPLY, ev.seq, ev))
        return ev

    def ot(self, t, cid, state, **extra):
        self.emit(t, "ot_state", self.m.cells[cid]["plc"], {"cell": cid, "state": state, **extra},
                  topic=self.m.state_topic[cid])

    # ---- script
    def _script(self):
        t0 = to_sec(self.m.trigger["at"])
        if t0 != self.clock:
            raise ValueError("the S1 trigger must be at the 08:00 start")
        cid = self.m.trigger["cell"]
        if self.run != "no_fault":
            self.ot(t0, cid, "DOWN", reason="OP40_NUTRUNNER_FAULT")
            asset = self.m.trigger["asset"]
            self.emit(t0, "ot_state", asset, {"asset": asset, "cell": cid, "state": "FAULT"},
                      topic=self.m.asset_topic[asset])
            held = [w for w in self.m.wip if w["cell"] == cid and w["hold"]]
            if held:
                self.emit(t0 + 120, "qms_hold", "QMS",
                          {"hold": held[0]["hold"], "cell": cid, "items": [w["id"] for w in held],
                           "slots": sorted(n for w in held for n in w["slots"]),
                           "reason": "interrupted work in progress after cell fault"})
            self.emit(t0 + 180, "cmms_workorder", "CMMS",
                      {"work_order": self.m.trigger["cmms_work_order"], "asset": asset,
                       "status": "OPEN", "restore_estimate": self.m.cmms_estimate,
                       "estimate_confirmed": False},
                      ingest_t=t0 + 480)
        self.emit(to_sec(self.state["dock_cutoff_template"]["cutoff"]), "dock_cutoff", "WMS",
                  {"lane": self.state["dock_cutoff_template"]["lane"]})

    # ---- main loop: time-stepped, (t, phase, seq) ordered
    def run_sim(self):
        self._script()
        t = self.clock
        while True:
            while self.heap and self.heap[0][0] == t:
                _, phase, _, ev = heapq.heappop(self.heap)
                if phase == _APPLY:
                    self.apply(ev)
                else:
                    self.observe(ev)
            self.dispatch(t)
            if self.heap and self.heap[0][0] == t:
                continue
            if not self.heap:
                break
            nxt = self.heap[0][0]
            assert nxt > t, "clock never passes an unapplied event"
            t = self.clock = nxt
            self.state["clock"] = fmt(t)

    def apply(self, ev: Event):
        self.clock = ev.t
        handler = getattr(self, f"on_{ev.type}", None)
        if handler:
            handler(ev)
        self.log.append(ev)
        heapq.heappush(self.heap, (ev.ingest_t, _DELIVER, ev.seq, ev))
        self.check_invariants()

    # ---- physical handlers
    def on_ot_state(self, ev):
        cid = ev.payload.get("cell")
        if "asset" in ev.payload or cid not in self.state["cells"]:
            return
        if ev.payload["state"] == "DOWN" and self.cells[cid]["busy"]:
            raise AssertionError("the S1 script faults the cell before it starts work")
        self.state["cells"][cid]["state"] = ev.payload["state"]
        self.cells[cid]["reported"] = ev.payload["state"]

    def on_qms_hold(self, ev):
        for n in ev.payload["slots"]:
            key = (ev.payload["cell"], n)
            if key in self.kits:
                self.kits[key]["held"] = True

    def on_approval(self, ev):
        if self.incident is None or ev.t > to_sec(self.incident["approval_deadline"]):
            raise AssertionError("approval needs an open incident within its deadline")
        self.approval = {"id": ev.payload["id"], "plan_id": ev.payload["plan_id"],
                         "approver_role": ev.payload["approver_role"],
                         "approved_at": fmt(ev.t), "deadline": self.incident["approval_deadline"]}
        rec = self.incident["recommendation"]
        base = {"approval_id": self.approval["id"], "plan_id": rec["id"]}
        self.emit(ev.t, "write", "FLOWSTATE",
                  {**base, "system": "MES", "action": "route_slots",
                   "items": {"slots": rec["slots"], "from_cell": rec["from_cell"],
                             "to_cell": rec["to_cell"], "routings": rec["routings"]}})
        self.emit(ev.t, "write", "FLOWSTATE",
                  {**base, "system": "WMS", "action": "reserve", "items": dict(rec["allocation"])})
        self.emit(ev.t, "write", "FLOWSTATE",
                  {**base, "system": "MES", "action": "release_kit_orders",
                   "items": {"slots": rec["slots"], "cell": rec["to_cell"]}})

    def on_write(self, ev):
        p = ev.payload
        # Approval gate: every write needs a recorded approval at or before its time.
        if (self.approval is None or p["approval_id"] != self.approval["id"]
                or ev.t < to_sec(self.approval["approved_at"])):
            raise AssertionError("write without approval")
        if p["system"] not in ALLOWED_WRITE_SYSTEMS:
            raise AssertionError(f"write to {p['system']} is never allowed")
        status = "applied"
        if p["action"] == "route_slots":
            to = p["items"]["to_cell"]
            for n in p["items"]["slots"]:
                if self.slots[n]["status"] == RELEASED:
                    raise AssertionError("cannot re-route a released slot")
                self.cells[self.slots[n]["cell"]]["queue"].remove(n)
                self.slots[n]["cell"] = to
                self.cells[to]["queue"].append(n)
                self.rerouted.add(n)
        elif p["action"] == "reserve":
            inv = self.state["inventory"]
            if any(inv[c]["available"] < q for c, q in p["items"].items()):
                status = "rejected_insufficient_available"
            else:
                for c, q in p["items"].items():
                    inv[c]["available"] -= q
                    inv[c]["reserved"] += q
        elif p["action"] == "release_kit_orders":
            reserved = any(w["action"] == "reserve" and w["status"] == "applied" for w in self.writes)
            if not reserved:
                status = "rejected_no_reservation"
            else:
                self.emit(ev.t, "kitting_started", "WMS",
                          {"slots": p["items"]["slots"], "cell": p["items"]["cell"], "from": "WH-SM"})
                self.emit(ev.t + self.m.kitting_s, "kitting_done", "WMS",
                          {"slots": p["items"]["slots"], "cell": p["items"]["cell"], "from": "WH-SM"})
        else:
            raise AssertionError(f"unknown write action {p['action']}")
        self.writes.append({"id": f"WR-{len(self.writes) + 1:04d}", "at": fmt(ev.t),
                            "approval_id": p["approval_id"], "plan_id": p["plan_id"],
                            "system": p["system"], "action": p["action"],
                            "items": copy.deepcopy(p["items"]), "status": status})

    def on_kitting_done(self, ev):
        for n in ev.payload["slots"]:
            self.kits[(ev.payload["cell"], n)] = {"held": False}

    def on_changeover_done(self, ev):
        cid = ev.payload["cell"]
        self.state["cells"][cid]["setup"] = ev.payload["to"]
        self.cells[cid]["busy"] = False

    def on_module_released(self, ev):
        cid, n = ev.payload["cell"], ev.payload["slot"]
        self.cells[cid]["busy"] = False
        slot = self.slots[n]
        slot["status"] = RELEASED
        slot["serial"] = ev.payload["serial"]
        if all(s["status"] == RELEASED for s in self.slots.values()):
            self.emit(ev.t, "staging_started", "WMS",
                      {"shipment": self.state["order"]["shipment"],
                       "lane": self.state["dock_cutoff_template"]["lane"]})
            self.emit(ev.t + self.m.staging_s, "shipment_ready", "WMS",
                      {"shipment": self.state["order"]["shipment"],
                       "racks": _load_order(self.state["slots"])})

    def on_shipment_ready(self, ev):
        self.ready_at = ev.t

    def on_dock_cutoff(self, ev):
        released = [n for n, s in self.slots.items() if s["status"] == RELEASED]
        racks = _load_order(self.state["slots"])
        complete = [r for r in racks
                    if all(s["status"] == RELEASED for s in self.slots.values() if s["rack"] == r)]
        ev.payload.update({"released_slots": len(released), "complete_racks": len(complete),
                           "shipment_ready": self.ready_at is not None and self.ready_at <= ev.t})

    # ---- FlowState observer: sees an event only once it is ingested
    def observe(self, ev: Event):
        if self.incident is not None or ev.type != "ot_state":
            return
        impact = derive_impact(self.state, ev.to_dict())
        if impact is None or not impact["slots"]:
            return
        plan = _plan_recovery(self.m, self.state, impact, ev.ingest_t)
        self.incident = {
            "id": "INC-0001",
            "opened_at": fmt(ev.ingest_t),
            "trigger": {"seq": ev.seq, "source": ev.source, "topic": ev.topic},
            "impact": impact,
            "binding_component": plan["binding_component"] if plan else None,
            "approval_deadline": plan["approval_deadline"] if plan else None,
            "recommendation": plan,
        }
        self.state["incidents"].append(self.incident["id"])
        t = ev.ingest_t
        self.emit(t, "incident_opened", "FLOWSTATE", {"incident": "INC-0001", "cell": impact["cell"]})
        self.emit(t, "impact_derived", "FLOWSTATE", {"incident": "INC-0001", **copy.deepcopy(impact)})
        if plan:
            self.emit(t, "recommendation", "FLOWSTATE", {"incident": "INC-0001", **copy.deepcopy(plan)})
        if self.run == "recovery":
            if plan is None:
                raise ValueError("no feasible plan to approve")
            if self.approve_at < t:
                raise ValueError("approval cannot precede the recommendation")
            self.emit(self.approve_at, "approval", "HUMAN",
                      {"id": "APR-0001", "plan_id": plan["id"], "approver_role": "materials_manager",
                       "decision": "approved"})

    # ---- cells: start work at the end of each time step
    def dispatch(self, t):
        for cid in sorted(self.cells):
            c, st = self.cells[cid], self.state["cells"][cid]
            if c["busy"] or st["state"] == "DOWN":
                continue
            if not c["queue"]:
                self._report(t, cid, "IDLE")
                continue
            n = c["queue"][0]
            sku = self.slots[n]["sku"]
            ok, why = self.m.routing_gate(sku, cid)
            if not ok:
                self._report(t, cid, "BLOCKED_ROUTING", why)
                continue
            if st["setup"] != sku:
                dur = self.m.changeover_s(cid, st["setup"], sku)
                extra = 0
                if self.extra_pending and n in self.rerouted:
                    extra, self.extra_pending = self.extra_delay_s, False
                c["busy"] = True
                self._report(t, cid, "CHANGEOVER")
                self.emit(t, "changeover_started", self.m.cells[cid]["plc"],
                          {"cell": cid, "from": st["setup"], "to": sku, "planned_min": dur // 60})
                payload = {"cell": cid, "from": st["setup"], "to": sku, "added_delay_min": extra // 60}
                fx_ids = self.m.routings[(sku, cid)]["fixtures"]
                gs = [f for f, v in self.m.fixtures.items() if v["type"] == "golden_sample" and v["cell"] == cid]
                if len(fx_ids) > 1 and gs:
                    payload["first_off"] = {"golden_sample": gs[0], "result": "PASS"}
                self.emit(t + dur + extra, "changeover_done", self.m.cells[cid]["plc"], payload)
                continue
            kit = self.kits.get((cid, n))
            if kit is None:
                self._report(t, cid, "WAITING_MATERIAL", f"no kit for slot {n}")
                continue
            if kit["held"]:
                self._report(t, cid, "BLOCKED_QUALITY", f"kit for slot {n} on QMS hold")
                continue
            c["queue"].pop(0)
            c["busy"] = True
            del self.kits[(cid, n)]
            self._report(t, cid, "RUNNING")
            self.serial_n += 1
            self.emit(t + self.m.cycle_s(sku, cid), "module_released", "MES",
                      {"slot": n, "cell": cid, "sku": sku,
                       "serial": f"{self.serial_prefix}-{self.serial_n:03d}",
                       "op80": "released: OP40/OP60 OK, no open hold"},
                      topic="lss/port-alder/mes/serial/released")

    def _report(self, t, cid, state, reason=None):
        if self.cells[cid]["reported"] == state:
            return
        self.cells[cid]["reported"] = state
        if state.startswith(("WAITING", "BLOCKED")):
            self.emit(t, "gate_blocked", "MES", {"cell": cid, "gate": state, "reason": reason})
        else:
            self.ot(t, cid, state)

    # ---- invariants
    def check_invariants(self):
        for comp, rec in self.state["inventory"].items():
            init = self.initial_inventory[comp]
            assert rec["on_hand"] == rec["quarantine"] + rec["reserved"] + rec["available"], comp
            assert rec["quarantine"] == init["quarantine"] and rec["hold"] == init["hold"], \
                f"held stock of {comp} must stay quarantined"
            assert rec["reserved"] - init["reserved"] <= init["available"], \
                f"reservation of {comp} would draw on held stock"
            assert rec["available"] >= 0, comp
        for w in self.writes:
            assert w["system"] in ALLOWED_WRITE_SYSTEMS

    # ---- result
    def outcome(self):
        cutoff = to_sec(self.state["dock_cutoff_template"]["cutoff"])
        ready = self.ready_at
        missing = sorted(n for n, s in self.slots.items() if s["status"] != RELEASED)
        full = ready is not None and ready <= cutoff
        late_at = cutoff - self.m.staging_s
        released_at = {e.payload["slot"]: e.t for e in self.log if e.type == "module_released"}
        late = sorted(n for n, s in self.slots.items()
                      if s["status"] != RELEASED or released_at.get(n, 0) > late_at)
        options = [] if full or self.incident is None else self.human_options(ready, cutoff, late)
        return {
            "cutoff": fmt(cutoff),
            "ready": fmt(ready) if ready is not None else None,
            "slack_min": (cutoff - ready) // 60 if ready is not None else None,
            "departure": None,
            "missing_slots": missing,
            "late_slots": late if not full else [],
            "full_on_time": full,
            "automatic_partial": False,
            "human_options": options,
        }

    def human_options(self, ready, cutoff, late):
        m = self.m
        window, partial = m.clause("Delivery window"), m.clause("Partial shipment")
        van = next(r for r in m.commercial["rate_card"] if "hot-shot" in r["desc"].lower())
        opts = []
        if ready is not None and ready > cutoff:
            opts.append({"id": "OPT-1", "action": "Ask the OEM to approve a short departure hold",
                         "minutes_needed": (ready - cutoff) // 60, "refs": [window, partial]})
            opts.append({"id": f"OPT-{len(opts) + 1}",
                         "action": "Hot-shot van after the trailer leaves, if the OEM accepts split delivery",
                         "refs": [van["id"], partial], "usd": van["usd"]})
        opts.append({"id": f"OPT-{len(opts) + 1}",
                     "action": "Ask the OEM for a written exception to ship partial; "
                               "these late positions would be empty",
                     "empty_slots": late, "refs": [partial]})
        # Options only: each needs an explicit OEM exception (C-2/C-3) that no
        # one has granted. No hold, split or partial-loading pattern is approved.
        for o in opts:
            o.update({"status": "awaiting_human_decision", "executed": False,
                      "requires_oem_exception": True, "oem_exception_granted": False})
        return opts


# --------------------------------------------------------------------------- API

def _validate(run, approve_at, extra_delay_min):
    if run not in RUNS:
        raise ValueError(f"run must be one of {RUNS} (S1 only), got {run!r}")
    if isinstance(extra_delay_min, bool) or not isinstance(extra_delay_min, int) \
            or not 0 <= extra_delay_min <= MAX_EXTRA_DELAY_MIN:
        raise ValueError(f"extra_delay_min must be an int in [0, {MAX_EXTRA_DELAY_MIN}]")
    if run != "recovery":
        if approve_at is not None:
            raise ValueError(f"{run} takes no approval")
        if extra_delay_min:
            raise ValueError("extra_delay_min is a sensitivity branch of recovery only")
        return None
    if approve_at is None:
        raise ValueError("recovery needs an explicit approve_at (HH:MM)")
    return to_sec(approve_at)


def replay(run: str, *, approve_at: str | None = None, extra_delay_min: int = 0) -> dict:
    approve_s = _validate(run, approve_at, extra_delay_min)
    fx = _load_fixture()
    if approve_s is not None:
        # Plan from the same 08:00 state the replay will see, to check the approval window.
        st = _initial_state(fx)
        m = _Master(fx)
        cid = m.trigger["cell"]
        fault = {"t": m.trigger["at"], "type": "ot_state", "source": st["cells"][cid]["plc"],
                 "topic": st["cells"][cid]["state_topic"], "payload": {"cell": cid, "state": "DOWN"}}
        plan = _plan_recovery(m, st, derive_impact(st, fault), to_sec(m.trigger["at"]))
        if plan is None:
            raise ValueError("no feasible recovery plan to approve")
        lo, hi = to_sec(START), to_sec(plan["approval_deadline"])
        if not lo <= approve_s <= hi:
            raise ValueError(f"approve_at must be within [{START}, {plan['approval_deadline']}]")
    sim = _Sim(fx, run, approve_s, extra_delay_min * 60)
    initial = copy.deepcopy(sim.state)
    sim.run_sim()
    events = [e.to_dict() for e in sim.log]
    keys = [(e.t, e.seq) for e in sim.log]
    assert keys == sorted(keys) and len(set(k[1] for k in keys)) == len(keys)
    return {
        "run": run,
        "started_by": "eval_control" if run == "no_fault" else "start_incident",
        "initial_state": initial,
        "events": events,
        "incident": copy.deepcopy(sim.incident),
        "approval": copy.deepcopy(sim.approval),
        "writes": copy.deepcopy(sim.writes),
        "outcome": sim.outcome(),
        "inventory": copy.deepcopy(sim.state["inventory"]),
    }


def view(result: dict, as_of: str) -> list:
    """Events that happened AND were ingested by as_of (no future leakage)."""
    cut = to_sec(as_of)
    return [e for e in result["events"] if to_sec(e["t"]) <= cut and to_sec(e["ingest_t"]) <= cut]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m plant.line_a_replay",
                                 description="Deterministic S1 (Cell A down) replay; prints JSON.")
    ap.add_argument("run", choices=RUNS)
    ap.add_argument("--approve-at", metavar="HH:MM")
    ap.add_argument("--extra-delay-min", type=int, default=0, metavar="N")
    args = ap.parse_args(argv)
    try:
        result = replay(args.run, approve_at=args.approve_at, extra_delay_min=args.extra_delay_min)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

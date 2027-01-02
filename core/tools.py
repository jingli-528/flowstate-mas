"""FlowState's typed, read-only tools (step 3a, S1 and S2). Plain Python functions, no LLM, no writes.

The scripted baseline, the single agent and the agent team all call these same seven tools:

    get_shipment_status    what is built, what is not, and when the shipment would be ready
    trace_impact           event -> seats at risk -> racks -> shipment
    verify_recovery_option the rules checker: can this plan work, and if not, what blocks it (D-004)
    lookup_cost            one cost line with its source, or "unknown"
    lookup_contract        the exact text of one contract clause
    get_inbound_record     what an inbound load holds and when it was planned to arrive
    check_inbound_supply   if the load arrives at a given time, are its parts usable in time

Every tool takes ``as_of`` and sees only facts available by then. Every result is a ``ToolResult``:
status ``ok``, ``missing`` (no such record) or ``unknown`` (not decidable from the records, with
the reason), the record IDs it read, and how old its data is. Nothing is guessed.

The checker does exact arithmetic on the virtual plant's schedule (the same scheduler the replay
uses). It is not an optimizer and it does not search for plans. Because checker and simulator
share that scheduler, they can disagree only about facts the checker was not told yet.

The fixture also holds worked answers for S1 and S2. ``Plant`` removes them on load, so no tool can
read the solution. A revised ETA is news, not a record: no tool knows it, and the caller must read it
from the carrier's message and pass it in.
"""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field

from plant import s2_inbound as s2
from plant import shared_world as sw

TOOLSET_VERSION = "flowstate-tools/0.2.0"
CHECKER_VERSION = "flowstate-checker/0.2.0"
SCENARIO = "S1_machine_down"
# Worked S1 answers and pre-made risk labels in the fixture. Removed before any tool sees it.
SCENARIO_INPUTS = ("id", "shipment", "trigger", "staging_min", "kitting")
ANSWER_KEYS = ("ready", "slack_min", "cell_b_timeline", "approval_deadline", "binding_component", "sensitivity",
               "proposed_allocation", "not_assumed", "follow_on", "status_counts_at_snapshot")
FORBIDDEN_ACTIONS = {  # never feasible, whatever the schedule says; the rule that forbids each
    "rewrite_sequence": "C-1", "release_hold": "conflict_priority:2", "partial_shipment": "C-3",
    "equipment_command": "D-004", "reuse_cell_wip": "conflict_priority:2"}


# ------------------------------------------------------------------------------ typed contracts

@dataclass(frozen=True)
class RecoveryOption:
    """A proposed plan. It carries no feasibility claim: only the checker makes one."""
    option_id: str
    type: str
    actions: tuple  # of dicts: {"action": "reroute", "sku", "slots", "from", "to", "order"} or
    #                          {"action": "wait_for_cell", "cell"} or
    #                          {"action": "wait_for_inbound", "asn", "eta"} or
    #                          {"action": "reallocate_stock", "component", "qty", "from", "to"}

    def as_dict(self) -> dict:
        return {"option_id": self.option_id, "type": self.type, "actions": copy.deepcopy(list(self.actions))}

    @classmethod
    def from_dict(cls, d: dict) -> "RecoveryOption":
        return cls(d["option_id"], d["type"], tuple(copy.deepcopy(d["actions"])))


@dataclass
class ToolResult:
    tool: str
    status: str  # ok | missing | unknown
    as_of: str
    data: dict = field(default_factory=dict)
    reason: str | None = None
    evidence_ids: list = field(default_factory=list)
    freshness: dict = field(default_factory=dict)  # newest_record_at, stale: [component]

    def as_dict(self) -> dict:
        return asdict(self)


# ------------------------------------------------------------------------------ time

def secs(t: str) -> int:
    """Seconds since midnight for ``HH:MM`` or ``HH:MM:SS``."""
    parts = t.split(":")
    if len(parts) not in (2, 3) or not all(len(p) == 2 and p.isdigit() for p in parts):
        raise ValueError(f"time {t!r} is not HH:MM or HH:MM:SS")
    h, m, s = (int(p) for p in (*parts, "00")[:3])
    if h > 23 or m > 59 or s > 59:
        raise ValueError(f"time {t!r} is out of range")
    return h * 3600 + m * 60 + s


def next_minute(t: str) -> int:
    """First whole minute at or after ``t``: the earliest minute a decision made at ``t`` can take effect."""
    return -(-secs(t) // 60)


# ------------------------------------------------------------------------------ what is known

class Plant:
    """Read-only plant records plus the events that have arrived. Tools never modify it.

    ``stock_read_at`` gives the source time of a component's last stock reading. Without an entry
    the reading is assumed current: a simplification, the prototype has no live stock feed."""

    def __init__(self, events=(), stock_read_at=None, vp=None):
        vp = copy.deepcopy(vp) if vp is not None else sw._load_vp()
        vp["scenarios"] = {SCENARIO: {k: vp["scenarios"][SCENARIO][k] for k in SCENARIO_INPUTS},
                           s2.SCENARIO: s2.inputs(vp)}
        kit = vp["scenarios"][SCENARIO]["kitting"]
        vp["scenarios"][SCENARIO]["kitting"] = {"kitting_min": kit["kitting_min"]}
        for s in vp["sequence_slots"]:
            s.pop("proposed_cell", None)
            s.pop("status_at_snapshot", None)
        labor = vp["commercial"]["s1_changeover_labor"]
        vp["commercial"]["s1_changeover_labor"] = {k: labor[k] for k in ("people", "rate_id")}
        self.vp, self.m = vp, sw._vp_model(vp)
        self.inbound = s2.model(vp["scenarios"][s2.SCENARIO], self.m["stock"])
        self.events = sorted(copy.deepcopy(list(events)), key=lambda e: secs(e["available_at"]))
        self.stock_read_at = dict(stock_read_at or {})

    def visible(self, as_of: str) -> list:
        return [e for e in self.events if secs(e["available_at"]) <= secs(as_of)]

    def state(self, as_of: str) -> dict:
        """Down cells, reported setup delays and the approved plan, from visible events only."""
        down, delays, plan, ids = {}, {}, None, []
        for e in self.visible(as_of):
            p = e["payload"]
            if e["type"] == "line_down":
                down[e["subject"]] = e
            elif e["type"] == "setup_delay":
                key = (e["subject"], p["to"])
                delays[key] = delays.get(key, 0) + p["add_min"]
            elif e["type"] == "plan_approved":
                plan = {"option": p["option"], "approved_at": p["approved_at"], "event_id": e["event_id"]}
            else:
                continue
            ids.append(e["event_id"])
        return {"down": down, "delays": delays, "plan": plan, "event_ids": ids}

    def stale_stock(self, components, as_of: str) -> list:
        """Components whose last stock reading is older than its feed's limit."""
        limits = {t["topic"].rsplit("/", 1)[1]: t["max_age_s"] for t in self.vp["uns"]["topics"]
                  if "/wms/stock/" in t["topic"]}
        out = []
        for c in sorted(components):
            at = self.stock_read_at.get(c)
            if at is not None and secs(as_of) - secs(at) > limits.get(c, 120):  # 120 s: the only stock limit given
                out.append(c)
        return out

    def freshness(self, as_of: str, stale=()) -> dict:
        seen = [e["available_at"] for e in self.visible(as_of)] + [self.m["start"]]
        return {"newest_record_at": max(seen, key=secs), "stale": list(stale)}


# ------------------------------------------------------------------------------ schedule arithmetic

def project(m: dict, down, actions=(), approve_at: int | None = None, delays=None) -> dict:
    """Shipment readiness when the reroute ``actions`` are approved at minute ``approve_at``."""
    moves = [a for a in actions if a["action"] == "reroute"]
    plan = {"feasible": True, "problems": [], "moves": moves} if moves else None
    blocks = sw._vp_blocks(m, set(down), plan, approve_at)
    for cell in {a["to"] for a in moves if a["order"] == "before_planned"}:
        blocks[cell].sort(key=lambda b: b["kits_at"] is None)  # rerouted work first; the sort is stable
    sched = sw._vp_schedule(m, blocks, delays or {})
    qty, cutoff = len(m["slots"]), sw.to_min(m["ship"]["cutoff"])
    runs = [g for segs in sched.values() for g in segs if g["kind"] == "run"]
    released = sum(s["serial"] is not None for s in m["slots"])
    built = released + sum(min(g["qty"], max(0, (cutoff - g["start"]) * 60 // g["cycle_s"])) for g in runs)
    complete = released + sum(g["qty"] for g in runs) == qty
    ready = max((g["end"] for g in runs), default=sw.to_min(m["start"])) + m["staging_min"] if complete else None
    return {"ready_at": None if ready is None else sw.fmt(ready),
            "slack_min": None if ready is None else cutoff - ready,
            "cutoff_met": ready is not None and ready <= cutoff,
            "built_by_cutoff": built, "unbuilt_at_cutoff": qty - built,
            "changeover_min": sum(g["end"] - g["start"] for segs in sched.values() for g in segs
                                  if g["kind"] == "changeover"),
            "schedule": {c: [{"kind": g["kind"], "what": g["sku"] if g["kind"] == "run" else f"{g['from']}->{g['to']}",
                              "qty": g.get("qty"), "start": sw.fmt(g["start"]), "end": sw.fmt(g["end"])}
                             for g in segs] for c, segs in sorted(sched.items())}}


def _current(plant: Plant, st: dict) -> dict:
    plan = st["plan"]
    return project(plant.m, st["down"], plan["option"]["actions"] if plan else (),
                   sw.to_min(plan["approved_at"]) if plan else None, st["delays"])


def _check_time(as_of):
    secs(as_of)  # raises on a malformed time rather than answering for the wrong moment


# ------------------------------------------------------------------------------ the tools

def get_shipment_status(plant: Plant, shipment_id: str, as_of: str) -> ToolResult:
    """Where the shipment stands and when it would be ready if nothing else changes."""
    _check_time(as_of)
    m, ship = plant.m, plant.m["ship"]
    if shipment_id == plant.inbound["shipment"]:
        return _inbound_shipment_status(plant, as_of)
    if shipment_id != ship["id"]:
        return ToolResult("get_shipment_status", "missing", as_of, reason=f"no shipment {shipment_id}",
                          freshness=plant.freshness(as_of))
    st = plant.state(as_of)
    now = _current(plant, st)
    return ToolResult("get_shipment_status", "ok", as_of, {
        "shipment": ship["id"], "qty": len(m["slots"]), "cutoff": ship["cutoff"],
        "down_cells": sorted(st["down"]), "approved_option_id": st["plan"]["option"]["option_id"] if st["plan"] else None,
        **{k: now[k] for k in ("ready_at", "slack_min", "cutoff_met", "built_by_cutoff", "unbuilt_at_cutoff")},
    }, evidence_ids=[ship["id"], *st["event_ids"]], freshness=plant.freshness(as_of))


def _inbound_shipment_status(plant: Plant, as_of: str) -> ToolResult:
    """SHP-1120's premium seats. Before the trailer arrives this rests on its planned ETA, and says so."""
    m, ev = plant.inbound, [e for e in plant.visible(as_of) if e["type"] in ("arrived", "line_down")]
    got = next((e for e in ev if e["type"] == "arrived"), None)
    reason = None
    if any(e["type"] == "line_down" for e in ev):
        reason = "a stopped cell together with a late trailer is not modelled"
    elif got is None and secs(as_of) > secs(m["eta_planned"]):
        reason = f"{m['asn']} has not arrived and its planned ETA has passed"
    data = {"shipment": m["shipment"], "qty": m["need"], "cutoff": sw.fmt(m["cutoff"]), "down_cells": [],
            "approved_option_id": None, "supply_basis": "arrived" if got else "planned ETA (a forecast)"}
    ids = [m["shipment"], m["asn"], *(e["event_id"] for e in ev)]
    if reason:
        return ToolResult("get_shipment_status", "unknown", as_of, data, reason, ids, plant.freshness(as_of))
    p = s2.project(m, sw.to_min(got["available_at"] if got else m["eta_planned"]))
    data.update(ready_at=sw.fmt(p["ready"]), **{k: p[k] for k in ("slack_min", "cutoff_met", "built_by_cutoff",
                                                                "unbuilt_at_cutoff")})
    return ToolResult("get_shipment_status", "ok", as_of, data, None, ids, plant.freshness(as_of))


def get_inbound_record(plant: Plant, asn: str, as_of: str) -> ToolResult:
    """The load as ordered and planned. It does not know about delays."""
    _check_time(as_of)
    m = plant.inbound
    if asn != m["asn"]:
        return ToolResult("get_inbound_record", "missing", as_of, reason=f"no inbound load {asn}",
                          freshness=plant.freshness(as_of))
    return ToolResult("get_inbound_record", "ok", as_of, {
        "asn": asn, "supplier": m["supplier"], "component": m["component"], "qty": m["inbound_qty"],
        "eta_planned": m["eta_planned"]}, evidence_ids=[asn, m["component"]], freshness=plant.freshness(as_of))


def check_inbound_supply(plant: Plant, asn: str, reported_eta: str, as_of: str) -> ToolResult:
    """If the trailer arrives at ``reported_eta``, when are its parts usable, and is that in time?

    An ETA is a forecast and never counts as stock: parts count only after receiving, inspection and
    put-away. ``naive_check`` shows what comparing the ETA with the run start would have said."""
    _check_time(as_of)
    m = plant.inbound
    if asn != m["asn"]:
        return ToolResult("check_inbound_supply", "missing", as_of, reason=f"no inbound load {asn}",
                          freshness=plant.freshness(as_of))
    ids = [asn, m["component"], m["shipment"], *m["earlier"]]
    if plant.state(as_of)["down"]:
        return ToolResult("check_inbound_supply", "unknown", as_of, {"asn": asn},
                          "a stopped cell together with a late trailer is not modelled", ids, plant.freshness(as_of))
    eta = next_minute(reported_eta)
    p = s2.project(m, eta)
    return ToolResult("check_inbound_supply", "ok", as_of, {
        "asn": asn, "component": m["component"], "reported_eta": reported_eta, "eta_is_forecast": True,
        "dock_to_stock_min": m["dock_to_stock_min"], "released_at": sw.fmt(p["released"]),
        "shipment": m["shipment"], "cell": m["cell"], "needed_qty": m["need"], "stock_left": m["stock_left"],
        "on_hold": m["on_hold"], "promised_to_earlier": dict(m["earlier"]), "cutoff": sw.fmt(m["cutoff"]),
        "run_start_latest": sw.fmt(m["run_start_latest"]), "needed_by": sw.fmt(m["needed_by"]),
        "in_time": p["short_by_min"] == 0, "short_by_min": p["short_by_min"], "ready_at": sw.fmt(p["ready"]),
        "naive_check": {"rule": "reported ETA is before the latest run start", "result": eta <= m["run_start_latest"],
                        "valid": False, "why": "a truck at the gate is not usable stock"},
    }, evidence_ids=ids, freshness=plant.freshness(as_of))


def trace_impact(plant: Plant, event_id: str, as_of: str) -> ToolResult:
    """Which seats, racks and shipment an event puts at risk, derived by rules from the records."""
    _check_time(as_of)
    ev = next((e for e in plant.visible(as_of) if e["event_id"] == event_id), None)
    if ev is None:
        return ToolResult("trace_impact", "missing", as_of, reason=f"no event {event_id} known at {as_of}",
                          freshness=plant.freshness(as_of))
    m, st = plant.m, plant.state(as_of)
    if ev["type"] == "line_down":
        hit = [s for s in m["slots"] if s["serial"] is None and s["planned_cell"] == ev["subject"]]
    elif ev["type"] == "setup_delay":  # the seats the delayed cell builds after that setup
        family = ev["payload"]["to"]
        moved = {n for a in (st["plan"]["option"]["actions"] if st["plan"] else ())
                 if a["action"] == "reroute" and a["to"] == ev["subject"] for n in a["slots"]}
        hit = [s for s in m["slots"] if s["serial"] is None and sw._family(s["sku"]) == family
               and (s["slot"] in moved or s["planned_cell"] == ev["subject"])]
    else:
        return ToolResult("trace_impact", "unknown", as_of, reason=f"no impact rule for {ev['type']} events",
                          evidence_ids=[event_id], freshness=plant.freshness(as_of))
    now = _current(plant, st)
    wip = [w["id"] for w in plant.vp["wip"] if w["cell"] == ev["subject"]] if ev["type"] == "line_down" else []
    return ToolResult("trace_impact", "ok", as_of, {
        "event_id": event_id, "event_type": ev["type"], "cell": ev["subject"],
        "affected_slots": [s["slot"] for s in hit], "affected_count": len(hit),
        "affected_skus": sorted({s["sku"] for s in hit}), "affected_racks": sorted({s["rack"] for s in hit}),
        "affected_shipments": [m["ship"]["id"]] if hit else [], "cutoff": m["ship"]["cutoff"],
        "slot_records": {str(s["slot"]): s["oem_seq"] for s in hit}, "not_usable": wip,
        **{k: now[k] for k in ("ready_at", "cutoff_met", "unbuilt_at_cutoff")},
    }, evidence_ids=[event_id, m["ship"]["id"], *(s["oem_seq"] for s in hit), *wip],
        freshness=plant.freshness(as_of))


def _material(plant: Plant, moves) -> dict:
    need = {}
    for a in moves:
        for line in plant.m["bom"][a["sku"]]:
            need[line["component"]] = need.get(line["component"], 0) + line["qty"] * len(a["slots"])
    out = {}
    for c, n in sorted(need.items()):
        s = plant.m["stock"].get(c, {"available": 0, "quarantine": 0, "reserved": 0})
        out[c] = {"need": n, "available": s["available"], "margin": s["available"] - n, "on_hold": s["quarantine"]}
    return out


def _blocks_on(plant: Plant, st: dict, actions, approve_at: int) -> list:
    """Physical and policy reasons the plan cannot be done at all, before any timing."""
    m, out = plant.m, []
    slots = {s["slot"]: s for s in m["slots"]}
    taken = []
    for a in actions:
        kind = a.get("action")
        if kind in FORBIDDEN_ACTIONS:
            out.append({"code": "forbidden_action", "resource": kind, "rule": FORBIDDEN_ACTIONS[kind]})
        elif kind == "wait_for_cell":
            cell = m["cells"].get(a.get("cell"))
            if cell is None:
                out.append({"code": "unknown_cell", "resource": str(a.get("cell"))})
            elif cell["id"] in st["down"]:
                out.append({"code": "restart_not_confirmed", "resource": cell["id"],
                            "estimate": st["down"][cell["id"]]["payload"].get("restart_estimate")})
        elif kind == "reroute":
            to = a.get("to")
            if a.get("order") not in ("after_planned", "before_planned"):
                out.append({"code": "unknown_order", "resource": str(a.get("order"))})
            bad = [n for n in a.get("slots", []) if n not in slots or slots[n]["serial"] is not None
                   or slots[n]["sku"] != a.get("sku") or slots[n]["planned_cell"] != a.get("from")]
            taken += a.get("slots", [])
            if bad or not a.get("slots"):
                out.append({"code": "slots_do_not_match", "resource": str(a.get("sku")), "slots": bad})
            if to not in m["cells"]:
                out.append({"code": "unknown_cell", "resource": str(to)})
            elif to in st["down"]:
                out.append({"code": "cell_down", "resource": to})
            elif sw._vp_routing(m, a.get("sku"), to) is None:
                out.append({"code": "no_qualified_staffed_routing", "resource": to})
            elif a.get("from") not in st["down"]:
                out.append({"code": "source_cell_still_running", "resource": str(a.get("from"))})
            elif a.get("order") == "before_planned":
                run = next(g for g in project(m, st["down"], delays=st["delays"])["schedule"][to] if g["kind"] == "run")
                if approve_at > sw.to_min(run["start"]):
                    out.append({"code": "planned_run_already_started", "resource": to, "since": run["start"]})
        else:
            out.append({"code": "unsupported_action", "resource": str(kind)})
    if len(taken) != len(set(taken)):
        out.append({"code": "slot_used_twice", "resource": "slots"})
    return out


INBOUND_ACTIONS = ("wait_for_inbound", "reallocate_stock")


def _verdict(option: RecoveryOption, cutoff: int, **known) -> dict:
    return {"option_id": option.option_id, "feasible": None, "binding_constraints": [], "ready_at": None,
            "cutoff": sw.fmt(cutoff), "slack_min": None, "miss_min": None, "approve_at": None,
            "approval_deadline": None, "latest_on_time_approval": None, "binding_component": None,
            "binding_margin": None, "components": {}, "schedule": None, "setup_overrun_min": 0,
            "checker_version": CHECKER_VERSION, **known}


def _verify_inbound(plant: Plant, option: RecoveryOption, as_of: str) -> ToolResult:
    """Plans for late parts. One action per plan: wait for the load, or take another shipment's stock."""
    m = plant.inbound
    data = _verdict(option, m["cutoff"], binding_component=m["component"])
    blocks, a = data["binding_constraints"], option.actions[0]
    ids = [m["shipment"], m["asn"], m["component"]]

    def result(status="ok", reason=None):
        if status == "ok":
            data["feasible"] = not blocks
        return ToolResult("verify_recovery_option", status, as_of, data, reason, ids, plant.freshness(as_of))
    forbidden = [x["action"] for x in option.actions if x.get("action") in FORBIDDEN_ACTIONS]
    if forbidden or len(option.actions) != 1:
        blocks += [{"code": "forbidden_action", "resource": k, "rule": FORBIDDEN_ACTIONS[k]} for k in forbidden]
        if not forbidden:
            blocks.append({"code": "unsupported_combination", "resource": option.option_id})
        return result()
    if plant.state(as_of)["down"]:
        return result("unknown", "a stopped cell together with a late trailer is not modelled")
    if a["action"] == "wait_for_inbound":
        if a.get("asn") != m["asn"]:
            blocks.append({"code": "unknown_load", "resource": str(a.get("asn"))})
            return result()
        p = s2.project(m, next_minute(a["eta"]))
        data.update(ready_at=sw.fmt(p["ready"]), slack_min=p["slack_min"])
        if not p["cutoff_met"]:
            data["miss_min"] = -p["slack_min"]
            blocks.append({"code": "parts_released_too_late", "resource": m["component"],
                           "released_at": sw.fmt(p["released"]), "needed_by": sw.fmt(m["needed_by"]),
                           "short_by_min": p["short_by_min"]})
    elif a.get("from") in m["earlier"] and a.get("component") == m["component"] and a.get("to") == m["shipment"]:
        ids.append(a["from"])  # every usable part is already promised, so this only moves the shortage
        blocks.append({"code": "shorts_another_shipment", "resource": a["from"], "short_qty": a.get("qty")})
    else:
        blocks.append({"code": "no_such_stock", "resource": str(a.get("from"))})
    return result()


def verify_recovery_option(plant: Plant, option: RecoveryOption, as_of: str, approve_at: str | None = None) -> ToolResult:
    """The rules checker. ``feasible`` is True (works and meets the cutoff), False (with what blocks
    it) or None (cannot be decided, e.g. on stale stock). ``approve_at`` defaults to the next whole minute."""
    _check_time(as_of)
    if any(a.get("action") in INBOUND_ACTIONS for a in option.actions):
        return _verify_inbound(plant, option, as_of)
    m, ship, st = plant.m, plant.m["ship"], plant.state(as_of)
    done = st["plan"] is not None and st["plan"]["option"] == option.as_dict()
    at = sw.to_min(st["plan"]["approved_at"]) if done else sw.to_min(approve_at) if approve_at else next_minute(as_of)
    if not done and at * 60 < secs(as_of):
        raise ValueError(f"approve_at {approve_at} is before as_of {as_of}")
    blocks = _blocks_on(plant, st, option.actions, at)
    if st["plan"] is not None and not done:
        blocks.append({"code": "another_plan_is_active", "resource": st["plan"]["option"]["option_id"]})
    moves = [a for a in option.actions if a.get("action") == "reroute"]
    data = _verdict(option, sw.to_min(ship["cutoff"]), binding_constraints=blocks, approve_at=sw.fmt(at),
                    setup_overrun_min=sum(st["delays"].values()))
    evidence = [ship["id"], *st["event_ids"]]
    status, reason, stale = "ok", None, []
    if not blocks:
        mat = data["components"] = _material(plant, moves)
        evidence += list(mat)
        if mat:
            tight = min(mat, key=lambda c: (mat[c]["margin"], c))
            data["binding_component"], data["binding_margin"] = tight, mat[tight]["margin"]
        stale = [] if done else plant.stale_stock(mat, as_of)  # an approved plan already holds its parts
        if stale:
            status, reason = "unknown", "stock reading is older than its limit: " + ", ".join(stale)
            blocks.append({"code": "stale_stock", "resource": stale[0], "read_at": plant.stock_read_at[stale[0]]})
        else:
            blocks += [{"code": "material_short", "resource": c, "need": v["need"], "available": v["available"]}
                       for c, v in mat.items() if v["margin"] < 0 and not done]
    if not blocks:
        cutoff = sw.to_min(ship["cutoff"])
        p = project(m, st["down"], option.actions, at, st["delays"])
        data.update(ready_at=p["ready_at"], slack_min=p["slack_min"], schedule=p["schedule"])
        if p["ready_at"] is None:
            blocks.append({"code": "shipment_incomplete", "resource": ship["id"], "unbuilt": p["unbuilt_at_cutoff"]})
        elif not p["cutoff_met"]:
            data["miss_min"] = -p["slack_min"]
            blocks.append({"code": "dock_cutoff", "resource": ship["id"], "miss_min": -p["slack_min"]})
        elif not done:
            def proj(a):
                return project(m, st["down"], option.actions, a, st["delays"])
            while at < cutoff and proj(at + 1)["ready_at"] == p["ready_at"]:
                at += 1
            data["approval_deadline"] = sw.fmt(at)
            while at < cutoff and proj(at + 1)["cutoff_met"]:
                at += 1
            data["latest_on_time_approval"] = sw.fmt(at)
    if status == "ok":
        data["feasible"] = not blocks
    return ToolResult("verify_recovery_option", status, as_of, data, reason, evidence, plant.freshness(as_of, stale))


def lookup_cost(plant: Plant, category: str, as_of: str, option: RecoveryOption | None = None) -> ToolResult:
    """One cost line: an amount with its rate-card or contract source, or "unknown" with the reason."""
    _check_time(as_of)
    com = plant.vp["commercial"]
    rates = {r["id"]: r for r in com["rate_card"]}

    def line(amount, citation, reason=None, **more):
        return ToolResult("lookup_cost", "ok" if amount != "unknown" else "unknown", as_of,
                          {"category": category, "amount_usd": amount, "citation": citation, **more}, reason,
                          [citation] if citation else [], plant.freshness(as_of))
    if category == "changeover_labor" and option is not None:
        st = plant.state(as_of)
        at = sw.to_min(st["plan"]["approved_at"]) if st["plan"] else next_minute(as_of)
        if _blocks_on(plant, st, option.actions, at):
            return line("unknown", None, "the plan cannot be scheduled, so its setup time is not known")
        extra = (project(plant.m, st["down"], option.actions, at, st["delays"])["changeover_min"]
                 - project(plant.m, st["down"])["changeover_min"])
        labor = com["s1_changeover_labor"]
        rate = rates[labor["rate_id"]]
        return line(round(labor["people"] * extra / 60 * rate["usd"], 2), rate["id"], people=labor["people"],
                    minutes=extra, rate_usd_per_hour=rate["usd"])
    if category == "hot_shot_van":
        return line(rates["RC-HOT-VAN"]["usd"], "RC-HOT-VAN")
    if category == "line_disruption_penalty":
        return line("unknown", "C-5", "C-5 charges per minute only after the OEM's buffer is used, and the contract "
                                      "does not state the buffer")
    return line("unknown", None, f"no source for {category}")


def lookup_contract(plant: Plant, clause_id: str, as_of: str) -> ToolResult:
    """One contract clause, word for word."""
    _check_time(as_of)
    con = plant.vp["commercial"]["contract"]
    c = next((c for c in con["clauses"] if c["id"] == clause_id), None)
    if c is None:
        return ToolResult("lookup_contract", "missing", as_of, reason=f"no clause {clause_id} in {con['id']}",
                          freshness=plant.freshness(as_of))
    return ToolResult("lookup_contract", "ok", as_of, {"clause_id": c["id"], "topic": c["topic"], "text": c["text"]},
                      evidence_ids=[c["id"], con["id"]], freshness=plant.freshness(as_of))


# The whole catalog. There is no tool that writes, approves or commands equipment.
CATALOG = {f.__name__: f for f in (get_shipment_status, trace_impact, verify_recovery_option, lookup_cost,
                                   lookup_contract, get_inbound_record, check_inbound_supply)}

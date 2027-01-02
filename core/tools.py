"""FlowState's typed, read-only tools (step 3a, S1 only). Plain Python functions, no LLM, no writes.

The scripted baseline, the single agent and the agent team all call these same five tools:

    get_shipment_status    what is built, what is not, and when the shipment would be ready
    trace_impact           event -> seats at risk -> racks -> shipment
    verify_recovery_option the rules checker: can this plan work, and if not, what blocks it (D-004)
    lookup_cost            one cost line with its source, or "unknown"
    lookup_contract        the exact text of one contract clause

Every tool takes ``as_of`` and sees only facts available by then. Every result is a ``ToolResult``:
status ``ok``, ``missing`` (no such record) or ``unknown`` (not decidable from the records, with
the reason), the record IDs it read, and how old its data is. Nothing is guessed.

The checker does exact arithmetic on the virtual plant's schedule (the same scheduler the replay
uses). It is not an optimizer and it does not search for plans. Because checker and simulator
share that scheduler, they can disagree only about facts the checker was not told yet.

The fixture also holds S1's worked answers. ``Plant`` removes them on load (``ANSWER_KEYS``), so
no tool can read the solution.
"""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field

from plant import shared_world as sw

TOOLSET_VERSION = "flowstate-tools/0.1.0"
CHECKER_VERSION = "flowstate-checker/0.1.0"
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
    #                          {"action": "wait_for_cell", "cell"}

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
        vp["scenarios"] = {SCENARIO: {k: vp["scenarios"][SCENARIO][k] for k in SCENARIO_INPUTS}}
        kit = vp["scenarios"][SCENARIO]["kitting"]
        vp["scenarios"][SCENARIO]["kitting"] = {"kitting_min": kit["kitting_min"]}
        for s in vp["sequence_slots"]:
            s.pop("proposed_cell", None)
            s.pop("status_at_snapshot", None)
        labor = vp["commercial"]["s1_changeover_labor"]
        vp["commercial"]["s1_changeover_labor"] = {k: labor[k] for k in ("people", "rate_id")}
        self.vp, self.m = vp, sw._vp_model(vp)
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


def verify_recovery_option(plant: Plant, option: RecoveryOption, as_of: str, approve_at: str | None = None) -> ToolResult:
    """The rules checker. ``feasible`` is True (works and meets the cutoff), False (with what blocks
    it) or None (cannot be decided, e.g. on stale stock). ``approve_at`` defaults to the next whole minute."""
    _check_time(as_of)
    m, ship, st = plant.m, plant.m["ship"], plant.state(as_of)
    done = st["plan"] is not None and st["plan"]["option"] == option.as_dict()
    at = sw.to_min(st["plan"]["approved_at"]) if done else sw.to_min(approve_at) if approve_at else next_minute(as_of)
    if not done and at * 60 < secs(as_of):
        raise ValueError(f"approve_at {approve_at} is before as_of {as_of}")
    blocks = _blocks_on(plant, st, option.actions, at)
    if st["plan"] is not None and not done:
        blocks.append({"code": "another_plan_is_active", "resource": st["plan"]["option"]["option_id"]})
    moves = [a for a in option.actions if a.get("action") == "reroute"]
    data = {"option_id": option.option_id, "feasible": None, "binding_constraints": blocks, "ready_at": None,
            "cutoff": ship["cutoff"], "slack_min": None, "miss_min": None, "approve_at": sw.fmt(at),
            "approval_deadline": None, "latest_on_time_approval": None, "binding_component": None,
            "binding_margin": None, "components": {}, "schedule": None, "setup_overrun_min": sum(st["delays"].values()),
            "checker_version": CHECKER_VERSION}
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
                                   lookup_contract)}

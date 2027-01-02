"""Runs one scenario with one controller and returns its trace.

The controller (script, single agent or agent team) is the only part that changes between
comparisons. This module owns everything else: when facts arrive, the scripted approver, the
approval gate, the mock writes, the simulated outcome and the trace.

- A controller reaches the plant only through ``Context.call``, and every call is traced.
- It cannot approve or write. Only ``_Run.approve`` writes, to mock systems, after the checker has
  passed the exact plan again at approval time. Each action runs once per plan.
- The approval is scripted (a stand-in for the materials manager) and says so in the trace.
- Message text and names are never recorded, only the message's ID.
- In S2 the trailer's real movements are traced as ``plant_event``. Tools learn of an arrival when it
  happens; the controller is not told.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from core import tools as tl
from plant import s2_inbound as s2
from plant import shared_world as sw
from plant.s1_trace import _canon

TRACE_VERSION = "flowstate-run/0.2.0"
DECISION_LAG_S = 20  # events at 08:00 are decided on at 08:00:20, as in the golden set
KINDS = ("run_start", "event", "plant_event", "tool_call", "brief", "reply", "approval", "approval_skipped", "write",
         "write_rejected", "outcome", "error", "run_end")
MOCK_WRITES = (("reserve_parts", "WMS"), ("change_schedule", "MES"))


@dataclass(frozen=True)
class Scenario:
    """What happens in a run. The controller sees events only as they arrive."""
    scenario_id: str
    events: tuple = ()
    approvals: tuple = ()  # times at which the scripted approver answers; a repeat is a redelivery
    stock_read_at: dict = field(default_factory=dict)
    people: dict = field(default_factory=dict)  # names a controller is shown (paired-run test); never traced
    requests: dict = field(default_factory=dict)  # event_id -> message or chat text; never traced
    arrival: str | None = None  # S2 only: when the trailer really arrives. The controller is never shown this


class Context:
    """The controller's only view of the world."""

    def __init__(self, run, as_of):
        self._run, self.as_of = run, as_of
        self.shipment_id = run.shipment
        self.approved_option = run.approved_option
        self.people, self.requests = dict(run.sc.people), dict(run.sc.requests)

    def call(self, tool: str, **args) -> dict:
        return self._run.call(tool, self.as_of, "controller", args)


def _hhmmss(s: int) -> str:
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}"


class _Run:
    def __init__(self, sc: Scenario, controller):
        self.sc, self.controller, self.recs = sc, controller, []
        self.plant = tl.Plant(sc.events, sc.stock_read_at)
        self.approved_option, self.brief = None, None
        m = self.plant.inbound
        self.physical = s2.timeline(m, sw.to_min(sc.arrival)) if sc.arrival else []
        self.shipment = m["shipment"] if sc.arrival else self.plant.m["ship"]["id"]
        self.cutoff = sw.fmt(m["cutoff"]) if sc.arrival else self.plant.m["ship"]["cutoff"]
        self.plant.events += [{"event_id": f"ARR-{e['subject']}", "available_at": e["t"], "type": "arrived",
                               "subject": e["subject"], "payload": e["payload"]}
                              for e in self.physical if e["type"] == "arrived"]

    def add(self, kind, t, **fields):
        rec = {"trace_version": TRACE_VERSION, "scenario_id": self.sc.scenario_id, "seq": len(self.recs),
               "kind": kind, "t": t, **fields}
        self.recs.append(rec)
        return rec

    def call(self, tool, as_of, caller, args) -> dict:
        if tool not in tl.CATALOG:
            raise ValueError("tool is not in the read-only catalog")
        result = tl.CATALOG[tool](self.plant, as_of=as_of, **args).as_dict()
        shown = {k: v.as_dict() if isinstance(v, tl.RecoveryOption) else v for k, v in args.items()}
        rec = self.add("tool_call", as_of, call_id=f"call-{len(self.recs):03d}", tool=tool, caller=caller,
                       args=shown, result=result)
        return json.loads(_canon({"call_id": rec["call_id"], "result": result}))  # a copy, so it cannot be edited

    def decide(self, t, events):
        as_of = _hhmmss(tl.secs(t) + DECISION_LAG_S)
        out = self.controller.decide(Context(self, as_of), json.loads(json.dumps(events)))
        if out is None:
            return
        out = dict(out)
        kind = out.pop("kind")
        if kind not in ("brief", "reply"):
            raise ValueError("a controller may return only a brief or a reply")
        rec = self.add(kind, as_of, known_as_of=as_of, **out)
        if kind == "brief":
            self.brief = rec

    def approve(self, t):
        """The scripted manager approves the recommended plan. The only path to a write."""
        b = self.brief
        if b is None or b["recommended_option_id"] is None:
            self.add("approval_skipped", t, reason="no recommended plan to approve")
            return
        option = next(o["option"] for o in b["ranked_options"] if o["option"]["option_id"] == b["recommended_option_id"])
        plan_id = f"PLAN-{option['option_id']}"
        aid = f"APR-{plan_id}"
        if self.approved_option == option:
            for action, system in MOCK_WRITES:
                self.add("write_rejected", t, plan_id=plan_id, action=action, system=system, approval_id=aid,
                         reason="duplicate: this action already ran for this plan")
            return
        opt = tl.RecoveryOption.from_dict(option)
        check = self.call("verify_recovery_option", t, "approval_gate", {"option": opt, "approve_at": t})
        if check["result"]["data"]["feasible"] is not True:
            self.add("approval_skipped", t, reason="the plan no longer passes the checker")
            return
        self.add("approval", t, approval_id=aid, plan_id=plan_id, option=option, scripted=True,
                 approver_role="materials_manager", brief_seq=b["seq"], call_id=check["call_id"])
        self.approved_option = option
        self.plant.events.append({"event_id": aid, "available_at": t, "type": "plan_approved", "subject": plan_id,
                                  "payload": {"option": option, "approved_at": t}})
        self.plant.events.sort(key=lambda e: tl.secs(e["available_at"]))
        parts = {c: v["need"] for c, v in check["result"]["data"]["components"].items()}
        for action, system in MOCK_WRITES:
            self.add("write", t, plan_id=plan_id, action=action, system=system, approval_id=aid,
                     idempotency_key=f"{plan_id}:{action}", real_write=False,
                     detail=parts if action == "reserve_parts" else {"moves": option["actions"]})

    def outcome(self):
        """What the simulated plant did, and whether any reroute could still have met the cutoff."""
        if self.sc.arrival:
            return self.inbound_outcome()
        ship, end = self.plant.m["ship"], self.plant.m["end"]
        st = self.plant.state(end)
        now = tl._current(self.plant, st)
        best = now["cutoff_met"]
        for cell, ev in st["down"].items():  # hindsight: every reroute order, approved the minute it was known
            hit = [s for s in self.plant.m["slots"] if s["serial"] is None and s["planned_cell"] == cell]
            for to in sorted(set(self.plant.m["cells"]) - set(st["down"])):
                for order in ("after_planned", "before_planned"):
                    acts = [{"action": "reroute", "sku": sku, "slots": sl, "from": cell, "to": to, "order": order}
                            for sku, sl in sw._group(hit)]
                    best = best or tl.project(self.plant.m, st["down"], acts, sw.to_min(ev["available_at"]),
                                              st["delays"])["cutoff_met"]
        self.add("outcome", end, shipment=ship["id"], qty=len(self.plant.m["slots"]), cutoff=ship["cutoff"],
                 disrupted=bool(st["down"]), cutoff_reachable=best, plan_approved=st["plan"] is not None,
                 **{k: now[k] for k in ("ready_at", "slack_min", "cutoff_met", "built_by_cutoff",
                                        "unbuilt_at_cutoff")})

    def inbound_outcome(self):
        m = self.plant.inbound
        p = s2.project(m, sw.to_min(self.sc.arrival))
        # Hindsight. No other source exists in S2: held stock stays held, and the rest is promised.
        self.add("outcome", self.plant.m["end"], shipment=m["shipment"], qty=m["need"], cutoff=self.cutoff,
                 disrupted=self.sc.arrival != m["eta_planned"], cutoff_reachable=p["cutoff_met"],
                 plan_approved=self.approved_option is not None, ready_at=sw.fmt(p["ready"]),
                 **{k: p[k] for k in ("slack_min", "cutoff_met", "built_by_cutoff", "unbuilt_at_cutoff")})

    def go(self) -> list:
        m = self.plant.m
        self.add("run_start", m["start"], controller=self.controller.name, controller_version=self.controller.version,
                 toolset_version=tl.TOOLSET_VERSION, checker_version=tl.CHECKER_VERSION, synthetic=True,
                 fixture_sha256=hashlib.sha256(sw.VIRTUAL_PLANT_PATH.read_bytes()).hexdigest())
        cutoff = {"event_id": "CUTOFF-" + self.shipment, "available_at": self.cutoff, "type": "cutoff",
                  "subject": self.shipment, "payload": {}}
        todo = {}
        for e in (*self.sc.events, cutoff):
            todo.setdefault(tl.secs(e["available_at"]), ([], []))[0].append(e)
        for a in self.sc.approvals:
            todo.setdefault(tl.secs(a), ([], []))[1].append(a)
        for e in self.physical:
            todo.setdefault(tl.secs(e["t"]), ([], []))
        for now, (events, approvals) in sorted(todo.items()):
            for e in self.physical:
                if tl.secs(e["t"]) == now and e["type"] != "cutoff":
                    self.add("plant_event", e["t"], **{k: e[k] for k in ("type", "subject", "source", "payload")})
            for e in events:
                self.add("event", e["available_at"], event_id=e["event_id"], type=e["type"], subject=e["subject"],
                         payload=e["payload"])
            for a in approvals:
                self.approve(a)
            if events:
                self.decide(events[0]["available_at"], events)
        self.outcome()
        return self.recs


def seal(recs: list) -> str:
    """JSONL text ending in a ``run_end`` with the SHA-256 of everything before it."""
    body = "".join(_canon(r) + "\n" for r in recs)
    failed = any(r["kind"] == "error" for r in recs)
    end = {"trace_version": TRACE_VERSION, "scenario_id": recs[0]["scenario_id"], "seq": len(recs), "kind": "run_end",
           "t": recs[-1]["t"], "status": "fail" if failed else "pass",
           "content_sha256": hashlib.sha256(body.encode()).hexdigest()}
    return body + _canon(end) + "\n"


def run(sc: Scenario, controller) -> str:
    """The run's trace as JSONL. A crash is recorded as a failed run, without the exception's text."""
    r = _Run(sc, controller)
    try:
        r.go()
    except Exception as exc:  # noqa: BLE001  a failed run is a result, not a crash of the harness
        if not r.recs:
            raise
        r.add("error", r.recs[-1]["t"], error_type=type(exc).__name__ if type(exc).__module__ == "builtins" else "Exception")
    return seal(r.recs)


def check_trace(text: str) -> list:
    """Problems that make a trace unusable for scoring; empty when it is complete and consistent."""
    try:
        recs = [json.loads(x) for x in text.splitlines()]
        body = "".join(x + "\n" for x in text.splitlines()[:-1])
        out = []
        if recs[0]["kind"] != "run_start" or recs[-1]["kind"] != "run_end":
            return ["trace must start with run_start and end with run_end"]
        if recs[-1]["content_sha256"] != hashlib.sha256(body.encode()).hexdigest():
            out.append("digest mismatch: the trace was changed after it was written")
        if [r["seq"] for r in recs] != list(range(len(recs))):
            out.append("records are missing or out of order")
        times = [tl.secs(r["t"]) for r in recs]
        if times != sorted(times):
            out.append("time runs backwards")
        if any(r["kind"] not in KINDS or r["trace_version"] != TRACE_VERSION for r in recs):
            out.append("unknown record kind or version")
        if sum(r["kind"] == "outcome" for r in recs) != 1:
            out.append("exactly one outcome is required")
        if recs[-1]["status"] != "pass" or any(r["kind"] == "error" for r in recs):
            out.append("the run failed")
        for r in recs:
            if r["kind"] == "tool_call" and tl.secs(r["result"]["as_of"]) != tl.secs(r["t"]):
                out.append(f"{r['call_id']} answered for a different time than it was asked")
        return out
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        return [f"unreadable trace: {type(exc).__name__}"]

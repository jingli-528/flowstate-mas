"""Browser read model and run clock for the shared world (plant.shared_world).

One run at a time: the user picks an explicit (injection, response) pair, which selects
one shared-world path. A monotonic clock paces the shift; only events with t <= the run
clock are delivered, and ``view(result, as_of)`` is built from those events and the
entities visible at that time (path-added loads appear only once booked). Synthetic and
simulation only: no writes, no network, no agents.
"""

from __future__ import annotations

import copy
import threading
import time

from plant import shared_world as sw


class ResumeError(Exception):
    """A client cannot resume: unknown run or cursor gap. The UI must show degraded."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


INJECTIONS = {"none": "Normal shift (no disruption)", "line_a_outage": "Line A equipment fault",
              "trailer_delay": "Primary inbound trailer delay", "tier2_hold": "Tier 2 supplier quality hold"}
RESPONSES = {"no_action": "No action", "regular": "Alternate lot, regular service",
             "express": "Alternate lot, express service", "sister_spare": "Sister plant spare, shuttle",
             "maintenance_repair": "Line A maintenance repair (synthetic)"}
PAIRS = {("none", "no_action"): "normal", ("line_a_outage", "no_action"): "line_a_outage",
         ("line_a_outage", "maintenance_repair"): "line_a_repair",
         ("trailer_delay", "no_action"): "trailer_delay", ("tier2_hold", "no_action"): "tier2_wait",
         ("tier2_hold", "regular"): "tier2_regular", ("tier2_hold", "express"): "tier2_express",
         ("tier2_hold", "sister_spare"): "tier2_sister"}
_PAIR_OF = {p: k for k, p in PAIRS.items()}
_STAGES = ("loaded", "pickup", "arrived", "received", "released", "ready", "staging_started", "staged")


def path_for(injection, response) -> str:
    try:
        return PAIRS[(injection, response)]
    except (KeyError, TypeError):
        raise ValueError(f"no scripted path pairs injection {injection!r} with response {response!r}") from None


# --------------------------------------------------------------------------- view

def _option_row(name, proj, extra=None):
    row = {"option": name, "kind": None, "level": None, "service": None, "provider": None, "trailer": None,
           "source": None, "qty": 0, "usable_at": None, "resume_at": None, "assumed_approval_at": None,
           "deadlines": {"no_stop": None, "delivery": None}, "commitments": {}}
    row.update({k: proj.get(k) for k in ("runout_at", "stop_min", "completed_at", "staged_at", "on_time", "short_qty",
                                         "short_at_cutoff")})
    row.update(extra or {})
    return row


def view(result: dict, as_of: str) -> dict:
    """Dashboard view at ``as_of`` from entities and events with t <= as_of only."""
    snap = sw.snapshot(result, as_of)
    seen = set(snap["event_ids"])
    visible = [e for e in result["events"] if e["id"] in seen]
    ents = {k: v for k, v in result["entities"].items() if not v.get("added_by") or v["added_by"] in seen}
    by_line = {}
    for lid, state in snap["lines"].items():
        line = ents[lid]
        wid = sw._one(ents, "work_order", line=lid)
        work = ents[wid]
        oid = work["ships_on"]
        out, ov = ents[oid], snap["loads"][oid]
        proj = sw._project(ents, *sw._known(ents, visible, lid), lid)
        by_line[lid] = {
            "line": {"id": lid, "role": "line", "site": line["site"], "product": line["product"],
                     **state, "plan_qty": line["plan_qty"], "usable_stock": snap["stock"][line["consumes"]]["usable"]},
            "work_order": {"id": wid, "line": lid, "product": work["product"], "plan_qty": work["qty"], **state,
                           "remaining": work["qty"] - state["produced"], "rate_per_h": line["rate_per_h"],
                           "start": work["start"], "ships_on": oid, "cutoff": out["cutoff"]},
            "outbound": {"id": oid, "customer": out["customer"], "qty": out["qty"], "trailer": out["trailer"],
                         "cutoff": out["cutoff"], "status": ov["status"], "ready_at": ov.get("staged_at"),
                         "projected_ready": proj["staged_at"], "projected_on_time": proj["on_time"],
                         "short_at_cutoff": ov.get("short_at_cutoff")},
            "projection": proj,
        }
    lines = [v["line"] for v in by_line.values()]
    for sid in sw._ids(ents, "site", role="sister"):
        s, site = ents[sid], snap["sites"][sid]
        lines.append({"id": sid, "role": "sister", "name": s["name"], "on_hand": site["on_hand"],
                      "reserve": site["reserve"], "spare": site["spare"],
                      "commitments": [{"id": c, "customer": ents[c]["customer"], "qty": ents[c]["qty"],
                                       "ship_at": ents[c]["ship_at"], "trailer": ents[c]["trailer"],
                                       "state": st} for c, st in site["commitments"].items()]})

    loads = []
    for ld_id, lv in snap["loads"].items():
        ld = ents[ld_id]
        svc = ents[ld["service"]]
        mine = [e for e in visible if e["subject"] == ld_id]
        loads.append({"id": ld_id, "direction": "outbound" if ld["kind"] == "outbound_load" else "inbound",
                      "role": ld.get("role", "customer"), "qty": ld["qty"],
                      "source": ld.get("supplier") or ld.get("from_site") or ld.get("line"),
                      "to": ld.get("to") or ld.get("customer"), "provider": svc["provider"],
                      "service": ld["service"], "level": svc["level"], "trailer": ld["trailer"],
                      "status": lv["status"], "eta": lv.get("eta"), "delayed_min": lv.get("delayed_min", 0),
                      "booked_at": next((e["t"] for e in mine if e["type"] == "booked"), None),
                      "stages": {e["type"]: e["t"] for e in mine if e["type"] in _STAGES}})

    imp_ev = next((e for e in reversed(visible) if e["type"] == "impact_derived"), None)
    impact, options = None, []
    options_basis = None
    deadlines = {"no_stop": None, "delivery": None}
    if imp_ev:
        p = imp_ev["payload"]
        options_basis = {"kind": "decision_time_projection", "approve_at": imp_ev["t"] if p["options"] else None}
        impact = {"t": imp_ev["t"], "id": imp_ev["id"], "cause": p["cause"], "shortage": p["shortage"],
                  "runout_at": p.get("runout_at", p["no_action"]["runout_at"]), "evidence": p["evidence"],
                  **{k: p[k] for k in ("load", "tier2_lot", "asn", "held_qty", "delay_min", "line") if k in p}}
        options.append(_option_row("no_action", p["no_action"]))
        for name, o in p["options"].items():
            common = {"assumed_approval_at": imp_ev["t"], "deadlines": o["approval_deadlines"],
                      "commitments": o["commitments"]}
            if o.get("kind") == "line_repair":
                extra = {"kind": "line_repair", "line": o["line"], "resume_at": o["resume_at"],
                         "repair_min": o["repair_min"], "verify_min": o["verify_min"], "synthetic": True}
            else:
                extra = {"kind": "supply", "level": o["level"], "service": o["service"],
                         "provider": ents[o["service"]]["provider"], "trailer": o["trailer"], "source": o["source"],
                         "qty": o["qty"], "usable_at": o["usable_at"]}
            options.append(_option_row(name, o["projected"], {**extra, **common}))
        for kind in deadlines:
            best = [(o["deadlines"][kind], o["option"]) for o in options if o["deadlines"][kind]]
            if best:
                at, opt = max(best)
                deadlines[kind] = {"at": at, "option": opt}

    appr = next((e for e in visible if e["type"] == "approval"), None)
    approval = None
    if appr:
        p = appr["payload"]
        decision_time = next(e["t"] for e in visible if e["id"] in p["evidence"] and e["type"] == "impact_derived")
        approval = {
            "t": appr["t"], "executed_at": appr["t"], "decision_projection_at": decision_time,
            "id": appr["id"], "option": p["option"], "kind": p.get("kind", "supply"), "line": p["line"],
            "qty": p.get("qty", 0), "usable_at": p.get("usable_at"), "service": p.get("service"),
            "scripted": True, "simulation_only": True,
            "deadlines": p["approval_deadlines"], "projected": p["projected"], "commitments": p["commitments"],
        }
        if approval["kind"] == "line_repair":
            approval.update({k: p[k] for k in ("resume_at", "repair_min", "verify_min", "synthetic")})

    a = by_line[sw.LINE_A]
    return {
        "as_of": as_of, "path": result["path"], "synthetic": True,
        "lines": lines,
        "work_order": a["work_order"], "work_orders": [v["work_order"] for v in by_line.values()],
        "line_b": by_line[sw.LINE_B],
        "suppliers": [{"id": i, "tier": ents[i]["tier"], "item": ents[i].get("part") or ents[i].get("component"),
                       **{k: ents[i][k] for k in ("lot", "available_qty", "approved", "proven") if k in ents[i]}}
                      for i in sw._ids(ents, "supplier")],
        "loads": loads,
        "outbound": a["outbound"], "projection": a["projection"], "impact": impact, "options": options,
        "options_basis": options_basis, "deadlines": deadlines, "approval": approval,
    }


# --------------------------------------------------------------------------- run clock

class WorldSession:
    """One shared-world run, paced on a monotonic clock. Thread-safe; simulation only."""

    SPEEDS = (60, 300, 600, 1200)  # simulated seconds per wall-clock second

    def __init__(self, *, clock=time.monotonic, speed: int = 600):
        self._clock = clock
        self.cond = threading.Condition()
        self._speed = self._check_speed(speed)
        self._known, self._results, self._seq = set(), {}, 0
        with self.cond:
            self._new_run("normal")

    def _check_speed(self, speed):
        if speed not in self.SPEEDS:
            raise ValueError(f"speed must be one of {self.SPEEDS}")
        return speed

    def _new_run(self, path, running=False):
        if path not in self._results:
            self._results[path] = sw.replay(path)
        self._seq += 1
        self.run_id = f"w{self._seq:04d}-{path}"
        self._known.add(self.run_id)
        self.path, self.result = path, self._results[path]
        self._start = sw.to_min(self.result["start"]) * 60
        self._end = sw.to_min(self.result["end"]) * 60
        self._base, self._anchor = self._start, (self._clock() if running else None)
        self._status = "running" if running else "ready"
        self._views = {}
        self.cond.notify_all()

    # ---- controls
    def start(self, injection, response):
        path = path_for(injection, response)
        with self.cond:
            self._new_run(path, running=True)
            return self.run_id

    def reset(self):
        with self.cond:
            self._new_run(self.path)
            return self.run_id

    def pause(self):
        with self.cond:
            if self._status == "running":
                self._base, self._anchor, self._status = self._now(), None, "paused"
            self.cond.notify_all()

    def resume(self):
        with self.cond:
            if self._status in ("paused", "ready"):
                self._anchor, self._status = self._clock(), "running"
            self.cond.notify_all()

    def set_speed(self, speed):
        with self.cond:
            speed = self._check_speed(speed)
            if self._anchor is not None:
                self._base, self._anchor = self._now(), self._clock()
            self._speed = speed
            self.cond.notify_all()

    # ---- clock and reads
    def _now(self) -> int:
        if self._anchor is None:
            return self._base
        now = self._base + int((self._clock() - self._anchor) * self._speed)
        if now >= self._end:
            self._base, self._anchor, self._status = self._end, None, "ended"
            return self._end
        return now

    def _state(self):
        now = self._now()
        as_of = sw.fmt(now // 60)
        events = self.result["events"]
        n = next((i for i, e in enumerate(events) if e["t"] > as_of), len(events))
        if as_of not in self._views:
            self._views = {as_of: view(self.result, as_of)}  # keep only the current minute
        run = {"run_id": self.run_id, "path": self.path, "injection": _PAIR_OF[self.path][0],
               "response": _PAIR_OF[self.path][1], "status": self._status, "speed": self._speed,
               "as_of": as_of, "start": self.result["start"], "end": self.result["end"], "delivered": n}
        return run, n, self._views[as_of]

    def snapshot(self, run_id=None, cursor=None) -> dict:
        with self.cond:
            run, n, v = self._state()
            superseded = run_id is not None and run_id != self.run_id
            if superseded:
                if run_id not in self._known:
                    raise ResumeError("unknown_run", f"run {run_id!r} is not known to this server")
                cursor = 0
            cursor = n if cursor is None else cursor
            if not 0 <= cursor <= n:
                raise ResumeError("cursor_gap", f"cursor {cursor} outside 0..{n}")
            events = [{**e, "cursor": i + 1} for i, e in enumerate(self.result["events"][:cursor])]
            return {"run": run, "cursor": cursor, "superseded": superseded, "events": copy.deepcopy(events),
                    "view": copy.deepcopy(v)}

    def after(self, run_id, cursor):
        """(current run_id, events with cursor > ``cursor`` now delivered, tick {run, view})."""
        with self.cond:
            run, n, v = self._state()
            new = ([{**e, "cursor": i + 1} for i, e in enumerate(self.result["events"]) if cursor <= i < n]
                   if run_id == self.run_id else [])
            return self.run_id, copy.deepcopy(new), {"run": run, "view": copy.deepcopy(v)}

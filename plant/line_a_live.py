"""Step 2a (PROJECT-PLAN 4e): replay-driven simulated UNS session for the Line A replay.

Stdlib only. No broker, no agents, no LLM, no network, no writes. Everything
shown in the browser is derived here, on the server, from replay events that
have become *available* on the simulated clock:

  replay(...) events --(envelope, cursor order)--> ReplaySession (paced by a
  monotonic clock) --(delivered prefix only)--> project() --> SSE / JSON

Contract (minimal event/trace contract, PROJECT-PLAN 4e)
  Envelope = virtual-plant section 9 fields (event_id, idempotency_key, producer,
  topic, source_ts, ingest_ts, seq, quality, schema, payload) + run_id + cursor.
  source_ts is the replay's simulated event time t; ingest_ts its simulated
  available-at time. Cursor is 1..N, strictly increasing, in (ingest_ts,
  source_ts, seq) order. No envelope is delivered before its ingest_ts.

Topics. Replay events that carry a UNS topic keep it. Other replay records map
to the section 9 topic their owner publishes on (qms/hold, cmms/workorder/<WO>,
flowstate/recommendation). Replay records with no section 9 topic (changeovers,
kitting, scripted approval and writes, staging, shipment readiness, dock
cutoff, the replay outcome) are published under ``lss/port-alder/sim/replay/<type>``
and flagged ``listed_topic: False``: they are replay records, not plant topics.
Topics the replay never emits (cell-b/count, wms/rack/*, edi/866, ...) are not
invented.

Freshness (simulated assumption, see SIM_ASSUMPTIONS). The replay reports state
by exception and has no edge heartbeat. A retained section 9 topic counts as
confirmed at the current simulated time while its producer is live; the review
control ``withhold(topic)`` stops that confirmation, so after the topic's
max_age_s it turns stale and is never shown as healthy.
"""

from __future__ import annotations

import copy
import json
import threading
import time
import uuid

from plant import line_a_replay as lar

ROOT = "lss/port-alder"
REPLAY_PREFIX = f"{ROOT}/sim/replay/"
START_S = lar.to_sec(lar.START)

PATHS = {
    "no_fault": {"run": "no_fault", "kwargs": {},
                 "label": "Steady state, no fault"},
    "no_action": {"run": "no_action", "kwargs": {},
                  "label": "Cell A down, no action"},
    "recovery": {"run": "recovery", "kwargs": {"approve_at": "08:20"},
                 "label": "Cell A down, scripted approval at 08:20"},
    "recovery_late": {"run": "recovery", "kwargs": {"approve_at": "08:20", "extra_delay_min": 7},
                      "label": "Cell A down, scripted approval at 08:20, +7 min changeover delay"},
}

SIM_ASSUMPTIONS = {
    "liveness": "Retained section 9 topics are confirmed at the current simulated time while their "
                "producer is live (implicit edge heartbeat; the replay reports by exception). "
                "withhold(topic) stops confirmation so the topic ages against max_age_s.",
    "stock": "WMS stock is the replay's 08:00 snapshot; the replay publishes no live stock topic, "
             "so scripted reservations are listed, not applied to the displayed numbers.",
    "outcome": "The replay outcome (readiness, human options) is published once, at the last "
               "event's ingest time, under sim/replay/outcome.",
}

_FLOWSTATE_TYPES = {"incident_opened", "impact_derived", "recommendation"}


def _topic_meta() -> dict:
    fx = json.loads(lar.FIXTURE_PATH.read_text(encoding="utf-8"))
    return {t["topic"]: {"max_age_s": t["max_age_s"], "retained": t["retained"], "owner": t["owner"]}
            for t in fx["uns"]["topics"]}


TOPIC_META = _topic_meta()


class ResumeError(Exception):
    """A client cannot resume: unknown run or cursor gap. The UI must show degraded."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


# --------------------------------------------------------------------------- envelopes

def topic_for(ev: dict) -> str:
    if ev.get("topic"):
        return ev["topic"]
    typ = ev["type"]
    if typ == "qms_hold":
        return f"{ROOT}/qms/hold"
    if typ == "cmms_workorder":
        return f"{ROOT}/cmms/workorder/{ev['payload']['work_order']}"
    if typ in _FLOWSTATE_TYPES:
        return f"{ROOT}/flowstate/recommendation"
    return REPLAY_PREFIX + typ


def build_envelopes(run_id: str, path: str, result: dict) -> list:
    """Replay result -> envelopes in cursor order (ingest_ts, source_ts, seq), cursor 1..N."""
    evs = sorted(result["events"], key=lambda e: (lar.to_sec(e["ingest_t"]), lar.to_sec(e["t"]), e["seq"]))
    out = []
    for e in evs:
        topic = topic_for(e)
        out.append({
            "run_id": run_id,
            "cursor": 0,
            "event_id": f"{run_id}/{e['seq']}",
            "idempotency_key": f"{e['source']}:{topic[len(ROOT) + 1:]}:{e['seq']}",
            "producer": e["source"],
            "topic": topic,
            "listed_topic": topic in TOPIC_META,
            "source_ts": e["t"],
            "ingest_ts": e["ingest_t"],
            "seq": e["seq"],
            "quality": "GOOD",
            "schema": f"flowstate.replay.{e['type']}.v1",
            "type": e["type"],
            "payload": copy.deepcopy(e["payload"]),
        })
    end = max((lar.to_sec(e["ingest_ts"]) for e in out), default=START_S)
    out.append({
        "run_id": run_id, "cursor": 0, "event_id": f"{run_id}/outcome",
        "idempotency_key": f"REPLAY:sim/replay/outcome:{path}", "producer": "REPLAY",
        "topic": REPLAY_PREFIX + "outcome", "listed_topic": False,
        "source_ts": lar.fmt(end), "ingest_ts": lar.fmt(end), "seq": None, "quality": "GOOD",
        "schema": "flowstate.replay.outcome.v1", "type": "outcome",
        "payload": copy.deepcopy(result["outcome"]),
    })
    for i, env in enumerate(out, 1):
        env["cursor"] = i
    return out


# --------------------------------------------------------------------------- projection

def _freshness(topic: str, last_s: int | None, sim_now: int, withheld: dict, live: bool):
    meta = TOPIC_META.get(topic)
    if meta is None or not meta["retained"]:
        return {"status": "event", "age_s": None if last_s is None else sim_now - last_s,
                "max_age_s": meta["max_age_s"] if meta else None}
    if last_s is None:
        return {"status": "unknown", "age_s": None, "max_age_s": meta["max_age_s"]}
    confirmed = last_s
    if topic in withheld:
        confirmed = max(last_s, withheld[topic])
    elif live:
        confirmed = sim_now
    age = max(0, sim_now - confirmed)
    return {"status": "stale" if age > meta["max_age_s"] else "fresh", "age_s": age,
            "max_age_s": meta["max_age_s"]}


def project(initial: dict, envelopes: list, *, sim_now: int, run: dict, withheld: dict | None = None) -> dict:
    """The one dashboard view. Pure: initial state + delivered envelopes + simulated clock.

    Envelopes are de-duplicated by event_id, so a redelivered event never counts twice.
    """
    withheld = withheld or {}
    seen, envs = set(), []
    for e in envelopes:
        if e["event_id"] in seen or e["run_id"] != run["run_id"]:
            continue
        seen.add(e["event_id"])
        envs.append(e)
    live = run["status"] in ("initial", "running", "paused", "complete")

    slots = initial["slots"]
    released = {s["slot"] for s in slots if s["status"] == lar.RELEASED}
    cell_released = {cid: 0 for cid in initial["cells"]}
    topics = {}
    cells = {cid: {"state": c["state"], "topic": c["state_topic"], "source_ts": lar.START,
                   "source": "initial snapshot 08:00"} for cid, c in initial["cells"].items()}
    for cid, c in cells.items():
        topics[c["topic"]] = {"cursor": 0, "source_ts": lar.START, "ingest_ts": lar.START,
                              "producer": initial["cells"][cid]["plc"], "schema": "flowstate.replay.initial_state.v1",
                              "payload": {"cell": cid, "state": c["state"]}, "last_s": START_S}
    impact = rec = approval = cmms = outcome = cutoff_ev = ready_ev = None
    incident = None
    holds, writes, delays, last_by_type = [], [], [], {}
    for e in envs:
        p, typ = e["payload"], e["type"]
        topics[e["topic"]] = {"cursor": e["cursor"], "source_ts": e["source_ts"], "ingest_ts": e["ingest_ts"],
                              "producer": e["producer"], "schema": e["schema"], "payload": p,
                              "last_s": lar.to_sec(e["source_ts"])}
        last_by_type[typ] = e
        if typ == "ot_state" and "asset" not in p and p.get("cell") in cells:
            cells[p["cell"]].update(state=p["state"], source_ts=e["source_ts"], source=e["producer"],
                                    reason=p.get("reason"))
        elif typ == "module_released":
            released.add(p["slot"])
            cell_released[p["cell"]] = cell_released.get(p["cell"], 0) + 1
        elif typ == "incident_opened":
            incident = {"id": p["incident"], "cell": p["cell"], "opened_at": e["ingest_ts"]}
        elif typ == "impact_derived":
            impact = {"cell": p["cell"], "shipment": p["shipment"], "slots": list(p["slots"]),
                      "racks": list(p["racks"]), "derived_at": e["ingest_ts"]}
        elif typ == "recommendation":
            rec = p
        elif typ == "qms_hold":
            holds.append({"hold": p["hold"], "cell": p["cell"], "items": p["items"], "slots": p["slots"],
                          "reason": p["reason"], "since": e["source_ts"]})
        elif typ == "cmms_workorder":
            cmms = p
        elif typ == "approval":
            approval = {"id": p["id"], "plan_id": p["plan_id"], "at": e["source_ts"],
                        "approver_role": p["approver_role"], "scripted": True}
        elif typ == "write":
            writes.append({"system": p["system"], "action": p["action"], "at": e["source_ts"],
                           "approval_id": p["approval_id"], "items": p["items"], "scripted": True})
        elif typ == "changeover_done" and p.get("added_delay_min"):
            delays.append({"cell": p["cell"], "to": p["to"], "added_delay_min": p["added_delay_min"],
                           "at": e["source_ts"]})
        elif typ == "dock_cutoff":
            cutoff_ev = e
        elif typ == "shipment_ready":
            ready_ev = e
        elif typ == "outcome":
            outcome = p

    # freshness per topic and per cell
    for t, v in topics.items():
        v["freshness"] = _freshness(t, v.pop("last_s"), sim_now, withheld, live)
        v["withheld"] = t in withheld
        v["listed_topic"] = t in TOPIC_META
    for cid, c in cells.items():
        fr = topics[c["topic"]]["freshness"]
        c["freshness"] = fr["status"]
        c["age_s"] = fr["age_s"]
        c["released_this_run"] = cell_released.get(cid, 0)
        c["display_state"] = c["state"] if fr["status"] == "fresh" else fr["status"].upper()

    order = initial["order"]
    qty = order["qty"]
    cutoff_s = lar.to_sec(initial["dock_cutoff_template"]["cutoff"])
    rack_slots = {}
    for s in slots:
        rack_slots.setdefault(s["rack"], []).append(s["slot"])
    racks = [{"rack": r, "total": len(ns), "filled": sum(1 for n in ns if n in released),
              "complete": all(n in released for n in ns)} for r, ns in rack_slots.items()]

    at_risk_slots = impact["slots"] if impact else []
    at_risk = {"slots": at_risk_slots, "open": [n for n in at_risk_slots if n not in released],
               "cell": impact["cell"] if impact else None,
               "derived_at": impact["derived_at"] if impact else None}

    # decision state, from the delivered stream only
    decision = None
    if incident is not None:
        deadline = rec["approval_deadline"] if rec else None
        if approval:
            decision = "approved_scripted"
        elif deadline and sim_now > lar.to_sec(deadline):
            decision = "deadline_passed"
        elif rec:
            decision = "waiting"
        else:
            decision = "no_feasible_plan"
        incident = {**incident, "decision": decision, "approval": approval,
                    "approval_deadline": deadline,
                    "recommendation": None if not rec else {
                        "id": rec["id"], "kind": rec["kind"], "from_cell": rec["from_cell"],
                        "to_cell": rec["to_cell"], "slots": rec["slots"],
                        "binding_component": rec["binding_component"],
                        "approval_deadline": rec["approval_deadline"], "projected": rec["projected"]}}

    readiness = {"cutoff": lar.fmt(cutoff_s), "countdown_s": cutoff_s - sim_now,
                 "lane": initial["dock_cutoff_template"]["lane"],
                 "projected_ready": None, "projected_slack_min": None, "projection_basis": None,
                 "actual_ready": ready_ev["source_ts"] if ready_ev else None,
                 "slack_min": None, "status": "not_available"}
    if ready_ev:
        readiness["slack_min"] = (cutoff_s - lar.to_sec(ready_ev["source_ts"])) // 60
    if rec:
        readiness["projected_ready"] = rec["projected"]["ready"]
        readiness["projected_slack_min"] = rec["projected"]["slack_min"]
        readiness["projection_basis"] = {
            "approved_scripted": f"{rec['id']} approved (scripted) at {approval['at']}" if approval else None,
            "waiting": f"only if {rec['id']} is approved by {rec['approval_deadline']}",
            "deadline_passed": f"{rec['id']} was not approved by {rec['approval_deadline']}; projection void",
        }.get(decision)
        if decision == "deadline_passed":
            readiness["projected_ready"] = readiness["projected_slack_min"] = None
    if cutoff_ev:
        readiness["status"] = "ready_on_time" if cutoff_ev["payload"]["shipment_ready"] else "missed"
        readiness["released_at_cutoff"] = cutoff_ev["payload"]["released_slots"]
        readiness["complete_racks_at_cutoff"] = cutoff_ev["payload"]["complete_racks"]
    elif ready_ev:
        readiness["status"] = "ready"
    elif incident is None:
        readiness["status"] = "no_incident"
    elif decision == "deadline_passed":
        readiness["status"] = "at_risk"
    else:
        readiness["status"] = "pending"
    if ready_ev and cutoff_ev and lar.to_sec(ready_ev["source_ts"]) > cutoff_s:
        readiness["status"] = "ready_late"

    # alerts: each from a delivered record, with owner and action context
    alerts = []
    for cid, c in cells.items():
        if c["state"] == "DOWN":
            wo = (f"{cmms['work_order']} {cmms['status']}, restore estimate {cmms['restore_estimate']} "
                  f"({'confirmed' if cmms['estimate_confirmed'] else 'estimate only, unconfirmed; PLC DOWN stands'})"
                  if cmms else "CMMS work order not received yet")
            alerts.append({"id": f"down-{cid}", "severity": "critical", "since": c["source_ts"],
                           "title": f"{cid} down ({c.get('reason') or 'no reason given'})",
                           "detail": wo, "owner": "Maintenance (CMMS)"})
    for h in holds:
        alerts.append({"id": f"hold-{h['hold']}", "severity": "warning", "since": h["since"],
                       "title": f"QMS hold {h['hold']} on {', '.join(h['items'])}",
                       "detail": f"Slots {', '.join(map(str, h['slots']))}: {h['reason']}", "owner": "Quality (QMS)"})
    if incident and incident["recommendation"]:
        r = incident["recommendation"]
        text = {
            "waiting": f"Decision needed by {r['approval_deadline']}: re-route {len(r['slots'])} slots "
                       f"{r['from_cell']} to {r['to_cell']} ({r['id']}); binding component {r['binding_component']}",
            "approved_scripted": f"{r['id']} approved at {approval['at'] if approval else ''} (scripted replay input, "
                                 "not an approval card)",
            "deadline_passed": f"Approval deadline {r['approval_deadline']} passed with no approval: "
                               f"{len(at_risk['open'])} slots cannot be built in time",
        }[decision]
        alerts.append({"id": "decision", "severity": "info" if decision == "approved_scripted" else "critical",
                       "since": incident["opened_at"], "title": text,
                       "detail": "The replay's deterministic plan; no write happens from this view.",
                       "owner": "Materials manager"})
    for d in delays:
        alerts.append({"id": f"delay-{d['cell']}", "severity": "warning", "since": d["at"],
                       "title": f"{d['cell']} changeover to {d['to']} overran by {d['added_delay_min']} min",
                       "detail": "Not known when the plan was made; projection no longer holds.",
                       "owner": "Production supervisor"})
    if readiness["status"] in ("missed", "ready_late"):
        if readiness["status"] == "ready_late":
            title = (f"{order['shipment']} ready {readiness['actual_ready']}, cutoff {readiness['cutoff']} "
                     f"missed by {-readiness['slack_min']} min")
        else:
            title = (f"{order['shipment']} not ready at {readiness['cutoff']}: "
                     f"{readiness['released_at_cutoff']} of {qty} released, "
                     f"{qty - readiness['released_at_cutoff']} not ready")
        alerts.append({"id": "cutoff-miss", "severity": "critical", "since": readiness["cutoff"], "title": title,
                       "detail": "No automatic partial. Human options are listed, none is chosen.",
                       "owner": "Materials manager with the OEM",
                       "options": [{"id": o["id"], "action": o["action"], "status": o["status"],
                                    "refs": o["refs"]} for o in (outcome or {}).get("human_options", [])]})

    stock = [{"component": c, **v} for c, v in initial["inventory"].items() if v["quarantine"] or v["hold"]]
    for t in list(topics):
        topics[t]["topic"] = t

    return {
        "run": {**run, "sim_time": lar.fmt(sim_now), "cursor": envs[-1]["cursor"] if envs else 0},
        "cells": cells,
        "order": {"shipment": order["shipment"], "qty": qty, "version": order["version"],
                  "cutoff": lar.fmt(cutoff_s), "lane": readiness["lane"],
                  "released": len(released), "remaining": qty - len(released)},
        "at_risk": at_risk,
        "racks": racks,
        "readiness": readiness,
        "incident": incident,
        "holds": holds,
        "stock": {"as_of": f"{lar.START} snapshot", "held_components": stock, "binding_component":
                  rec["binding_component"] if rec else None, "scripted_reservations":
                  [w for w in writes if w["action"] == "reserve"]},
        "writes_scripted": writes,
        "alerts": alerts,
        "outcome": outcome,
        "topics": dict(sorted(topics.items())),
        "events_delivered": len(envs),
    }


# --------------------------------------------------------------------------- session

class ReplaySession:
    """One live run at a time, paced on a monotonic clock. Thread-safe."""

    SPEEDS = (1, 10, 30, 60, 120, 300)

    def __init__(self, *, clock=time.monotonic, speed: int = 60):
        self._clock = clock
        self.cond = threading.Condition()
        self._known = set()
        self._speed = self._check_speed(speed)
        with self.cond:
            self._new_run(None)

    # ---- controls (simulation only; nothing here writes to any plant or mock system)
    def _check_speed(self, speed):
        if speed not in self.SPEEDS:
            raise ValueError(f"speed must be one of {self.SPEEDS}")
        return speed

    def _new_run(self, path):
        self.run_id = f"{path or 'initial'}-{uuid.uuid4().hex[:8]}"
        self._known.add(self.run_id)
        self.path = path
        self._base = START_S
        self._anchor = None
        self._withheld = {}
        self._status = "initial"
        self._initial = lar.initial_state()
        self._envs, self._end = [], START_S
        if path is not None:
            spec = PATHS[path]
            result = lar.replay(spec["run"], **spec["kwargs"])
            self._initial = result["initial_state"]
            self._envs = build_envelopes(self.run_id, path, result)
            self._end = max(lar.to_sec(e["ingest_ts"]) for e in self._envs)
            self._status = "running"
            self._anchor = self._clock()
        self.cond.notify_all()

    def start(self, path: str):
        if path not in PATHS:
            raise ValueError(f"path must be one of {sorted(PATHS)}")
        with self.cond:
            self._new_run(path)
            return self.run_id

    def reset(self):
        with self.cond:
            self._new_run(None)
            return self.run_id

    def pause(self):
        with self.cond:
            if self._status == "running":
                self._base, self._anchor = self._sim_now(), None
                self._status = "paused"
            self.cond.notify_all()

    def resume(self):
        with self.cond:
            if self._status == "paused":
                self._anchor = self._clock()
                self._status = "running"
            self.cond.notify_all()

    def set_speed(self, speed: int):
        with self.cond:
            speed = self._check_speed(speed)
            if self._anchor is not None:
                self._base, self._anchor = self._sim_now(), self._clock()
            self._speed = speed
            self.cond.notify_all()

    def withhold(self, topic: str, on: bool = True):
        """Review control: stop (or restore) liveness confirmation of one retained topic."""
        if topic not in TOPIC_META:
            raise ValueError("only section 9 topics can be withheld")
        with self.cond:
            if on:
                self._withheld.setdefault(topic, self._sim_now())
            else:
                self._withheld.pop(topic, None)
            self.cond.notify_all()

    # ---- clock
    def _sim_now(self) -> int:
        if self._anchor is None:
            return self._base
        now = self._base + int((self._clock() - self._anchor) * self._speed)
        if now >= self._end:
            self._base, self._anchor, self._status = self._end, None, "complete"
            return self._end
        return now

    def _delivered(self, sim_now) -> int:
        n = 0
        for e in self._envs:
            if lar.to_sec(e["ingest_ts"]) > sim_now:
                break
            n += 1
        return n

    def _run_info(self):
        spec = PATHS.get(self.path, {})
        kw = spec.get("kwargs", {})
        return {"run_id": self.run_id, "path": self.path, "label": spec.get("label", "Initial state (clock frozen)"),
                "status": self._status, "speed": self._speed,
                "scripted_approval_at": kw.get("approve_at"), "extra_delay_min": kw.get("extra_delay_min", 0),
                "withheld": sorted(self._withheld)}

    # ---- reads
    def snapshot(self, run_id: str | None = None, cursor: int | None = None) -> dict:
        """Projection as of ``cursor`` (default: everything available now) plus the delivered envelopes.

        A client resuming sends its run_id and last cursor. Superseded run -> fresh snapshot of the
        current run from cursor 0. Unknown run or a cursor beyond what was delivered -> ResumeError.
        """
        with self.cond:
            sim_now = self._sim_now()
            delivered = self._delivered(sim_now)
            superseded = False
            if run_id is not None and run_id != self.run_id:
                if run_id not in self._known:
                    raise ResumeError("unknown_run", f"run {run_id!r} is not known to this server")
                superseded, cursor = True, 0
            if cursor is None:
                cursor = delivered
            if not 0 <= cursor <= delivered:
                raise ResumeError("cursor_gap", f"cursor {cursor} outside 0..{delivered}")
            envs = self._envs[:cursor]
            as_of = sim_now if cursor == delivered else (lar.to_sec(envs[-1]["ingest_ts"]) if envs else START_S)
            proj = project(self._initial, envs, sim_now=as_of, run=self._run_info(), withheld=self._withheld)
            return {"run_id": self.run_id, "cursor": cursor, "superseded": superseded,
                    "projection": proj, "envelopes": copy.deepcopy(envs)}

    def after(self, run_id: str, cursor: int):
        """(current run_id, newly available envelopes with cursor > ``cursor``, projection now)."""
        with self.cond:
            sim_now = self._sim_now()
            delivered = self._delivered(sim_now)
            envs = self._envs[cursor:delivered] if run_id == self.run_id else []
            proj = project(self._initial, self._envs[:delivered], sim_now=sim_now, run=self._run_info(),
                           withheld=self._withheld)
            return self.run_id, copy.deepcopy(envs), proj

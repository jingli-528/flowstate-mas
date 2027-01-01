"""Shared world: one synthetic demo window, one clock, Line A with the Tier 2 supply story and
an independent Line B.

Scope (Jing: "one world, one clock"): deterministic, stdlib-only simulation. No
writes, network, agents, LLM, broker or deployment. plant/shared-world.json is only
read; the historical fixtures (virtual-plant.json, tier2-supplier-hold.json) are untouched.

Inputs: plant/shared-world.json declares the entities (demo window, sites, lines,
work orders, stock, suppliers, providers, services, trailers, loads and commitments),
the possible responses and per-path scripts. Everything else is derived here on a
single minute clock across the 08:00-17:00 demo window (a simulated time span, not a
staffed working period): stock, run-out, line stops and resumes, logistics
timestamps, staging, cutoff, approval deadlines and outcomes.

Rules
-----
* Every path starts from the same canonical entities. A path may add entities (a
  booked response load), never alter one. Path scripts are never exposed, so no
  entity or early event reveals an upcoming fault.
* Decision-time visibility: an impact or approval projection only sees events
  already emitted at that minute. It runs the same line engine on known supply
  (planned ETAs adjusted by visible ETA updates; held loads excluded; known
  faults assumed to persist).
* Loaded is not usable: stock counts toward the line only at its ``ready`` event
  (received, quality released and kitted). A held load is never released.
* The sister plant sends only its spare (on_hand - reserve); its reserve, its own
  outbound commitment and that commitment's trailer never move.
* ``snapshot(result, as_of)`` is built only from entities and events with
  ``t <= as_of``, never from the outcome.
* Lines are independent: each consumes its own released stock, ships its own work
  order on its own outbound load, and a disruption is projected only for the line that
  consumes the affected part. Line B (base modules, base kits) never draws blowers.
* Work orders are entities of their own, separate from the outbound loads they ship on.
* A move is accepted only if the service's provider owns the trailer and the quantity
  fits the trailer's ``capacity_units`` (load units: one per part or module); see
  ``check_move``. The fixture is checked on load and every approval before booking.
* A line repair (response ``kind: line_repair``, path ``line_a_repair``) restores the faulted
  line itself after a separate scripted approval: the line comes back up ``repair_min +
  verify_min`` after approval (explicitly synthetic inputs). It adds no stock, capacity or
  Line B resource and rewrites no work order or outbound load; resume, completion,
  readiness and the cutoff shortfall are derived on the same clock.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

FIXTURE_PATH = Path(__file__).resolve().parent / "shared-world.json"
VIRTUAL_PLANT_PATH = Path(__file__).resolve().parent / "virtual-plant.json"
WORLD = "FS_shared_world"
VP_WORLD = "FS_virtual_plant_S1"
PATHS = ("normal", "line_a_outage", "line_a_repair", "tier2_wait", "tier2_regular", "tier2_express",
         "tier2_sister")
EXTRA_PATHS = ("trailer_delay",)
ALL_PATHS = PATHS + EXTRA_PATHS
# S1 reconciliation (D-023): virtual-plant S1 replays on the same replay()/CLI, kept out of
# ALL_PATHS so the shared-world preview, its pairs and "all" are unchanged.
VP_PATHS = ("s1_normal", "s1_no_action", "s1_reroute", "s1_reroute_late")
LINE_A, LINE_B = "LINE-A", "LINE-B"

# Causal order within one minute. Script signals < derivations < logistics < line < outbound.
_RANK = {"window_open": 0, "tier2_hold_notice": 1, "tier1_lot_confirmation": 2, "eta_update": 2,
         "line_down": 2, "line_up": 2, "impact_derived": 3, "approval": 4, "booked": 5, "loaded": 6,
         "pickup": 7, "arrived": 8, "received": 9, "released": 10, "ready": 11,
         "line_started": 12, "line_resumed": 12, "line_stopped": 12, "line_completed": 13,
         "staging_started": 14, "staged": 15, "cutoff": 16, "window_close": 17}
_LINE_TICK_RANK = 12  # the line runs after supply of the same minute is ready
_CHAIN = ("arrived", "received", "released", "ready")
_HHMM = re.compile(r"([0-9]{2}):([0-9]{2})")


# --------------------------------------------------------------------------- time (minutes)

def to_min(t) -> int:
    if not isinstance(t, str):
        raise TypeError(f"time must be an HH:MM string, got {t!r}")
    m = _HHMM.fullmatch(t)
    if not m or int(m[1]) > 23 or int(m[2]) > 59:
        raise ValueError(f"time must be HH:MM (00:00-23:59), got {t!r}")
    return int(m[1]) * 60 + int(m[2])


def fmt(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _opt(m):
    return None if m is None else fmt(m)


# --------------------------------------------------------------------------- fixture

def _load_fixture() -> dict:
    """Fresh parse on every call, so no caller can mutate a shared copy."""
    fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    if fx.get("world") != WORLD or fx.get("synthetic") is not True:
        raise ValueError("fixture is not the synthetic shared world")
    ents = fx["entities"]
    for sid, s in ents.items():
        if s["kind"] == "site":
            committed = sum(c["qty"] for c in ents.values()
                            if c["kind"] == "site_commitment" and c["site"] == sid)
            if s["reserve"] != committed:
                raise ValueError(f"{sid}: reserve {s['reserve']} != committed {committed}")
    for lid in _ids(ents, "line"):
        line = ents[lid]
        rate = line["rate_per_h"]
        if not (isinstance(rate, int) and 1 <= rate <= 60):
            raise ValueError(f"{lid}: rate_per_h must be an integer 1..60 (one-minute clock)")
        wo_id = _one(ents, "work_order", line=lid)
        wo, oid = ents[wo_id], _outbound_of(ents, lid)
        if (wo["qty"], wo["start"], wo["product"]) != (line["plan_qty"], line["start"], line["product"]):
            raise ValueError(f"{wo_id}: qty/start/product must match {lid}")
        if wo["ships_on"] != oid or ents[oid].get("work_order") != wo_id or ents[oid]["qty"] != wo["qty"]:
            raise ValueError(f"{wo_id}: must ship on exactly its own outbound load ({oid})")
    for i, e in ents.items():
        if e["kind"] in ("inbound_load", "outbound_load", "site_commitment"):
            _require_move(ents, e["service"], e["trailer"], e["qty"], i)
    for name, resp in fx["responses"].items():
        if _is_repair(resp):
            if ents.get(resp["line"], {}).get("kind") != "line" or resp["order_id"] in ents:
                raise ValueError(f"response {name}: unknown line or order id already in use")
            for k in ("repair_min", "verify_min"):
                v = resp[k]
                if isinstance(v, bool) or not isinstance(v, int) or v < 0:
                    raise ValueError(f"response {name}: {k} must be a whole number of minutes")
            if resp.get("synthetic") is not True:
                raise ValueError(f"response {name}: repair durations must be declared synthetic")
            continue
        most = (ents[resp["site"]]["on_hand"] - ents[resp["site"]]["reserve"] if "site" in resp
                else ents[resp["supplier"]]["available_qty"])
        _require_move(ents, resp["service"], resp["trailer"], most, f"response {name}")
    return fx


def _is_repair(resp: dict) -> bool:
    """A response that restores a line itself (maintenance), as opposed to a supply move."""
    return resp.get("kind") == "line_repair"


def _ids(ents, kind, **match):
    return [i for i, e in ents.items() if e["kind"] == kind and all(e.get(k) == v for k, v in match.items())]


def _one(ents, kind, **match):
    found = _ids(ents, kind, **match)
    if len(found) != 1:
        raise ValueError(f"expected one {kind} {match}, found {found}")
    return found[0]


def _outbound_of(ents, lid):
    return _one(ents, "outbound_load", line=lid)


def _line_of_load(ents, load_id):
    """The line that consumes an inbound load's part at its destination site."""
    ld = ents[load_id]
    found = [lid for lid in _ids(ents, "line")
             if ents[ents[lid]["consumes"]]["part"] == ld["part"] and ents[lid]["site"] == ld["to"]]
    if len(found) != 1:
        raise ValueError(f"{load_id}: expected one consuming line, found {found}")
    return found[0]


def check_move(ents: dict, service_id, trailer_id, qty) -> list:
    """Problems with moving ``qty`` load units by ``service_id`` on ``trailer_id``; [] if
    the move can be accepted (provider owns the trailer and the quantity fits)."""
    svc, trl = ents.get(service_id), ents.get(trailer_id)
    problems = []
    if not isinstance(svc, dict) or svc.get("kind") != "service":
        problems.append(f"{service_id!r} is not a service")
    if not isinstance(trl, dict) or trl.get("kind") != "trailer":
        problems.append(f"{trailer_id!r} is not a trailer")
    if problems:
        return problems
    if ents.get(svc["provider"], {}).get("kind") != "provider":
        problems.append(f"service {service_id} has no known provider")
    if trl["provider"] != svc["provider"]:
        problems.append(f"trailer {trailer_id} belongs to {trl['provider']}, "
                        f"service {service_id} is run by {svc['provider']}")
    cap = trl.get("capacity_units")
    if isinstance(cap, bool) or not isinstance(cap, int) or cap <= 0:
        problems.append(f"trailer {trailer_id} declares no capacity in load units")
    elif isinstance(qty, bool) or not isinstance(qty, int) or qty < 0:
        problems.append(f"quantity {qty!r} is not a whole number of load units")
    elif qty > cap:
        problems.append(f"{qty} load units exceed trailer {trailer_id} capacity of {cap}")
    return problems


def _require_move(ents, service_id, trailer_id, qty, what):
    problems = check_move(ents, service_id, trailer_id, qty)
    if problems:
        raise ValueError(f"move rejected for {what}: " + "; ".join(problems))


def canonical_entities() -> dict:
    """The healthy start shared by every path; a fresh copy on every call."""
    return copy.deepcopy(_load_fixture()["entities"])


def _dock_min(svc: dict) -> int:
    return svc["receipt_min"] + svc["release_min"] + svc["kit_min"]


# --------------------------------------------------------------------------- line engine

class _Line:
    """Minute-stepped line. A module takes a unit of usable stock when it starts;
    progress is counted in sixtieths of a module (rate_per_h per running minute)."""

    def __init__(self, ent: dict, stock: int):
        self.start, self.rate, self.plan = to_min(ent["start"]), ent["rate_per_h"], ent["plan_qty"]
        self.per_unit = ent.get("per_unit", 1)
        self.stock, self.produced, self.progress = stock, 0, 0
        self.busy, self.down, self.status = False, False, "scheduled"

    def state(self) -> dict:
        return {"produced": self.produced, "progress": self.progress, "wip": int(self.busy),
                "usable_stock": self.stock}

    def tick(self, t: int) -> list:
        """Advance minute [t, t+1). Returns [(t, type, payload)] transitions."""
        if self.status == "complete" or t < self.start or self.down:
            return []
        out = []
        if not self.busy:
            if self.stock >= self.per_unit:
                self.stock -= self.per_unit
                self.busy = True
            else:
                if self.status != "stopped":
                    self.status = "stopped"
                    out.append((t, "line_stopped", {"reason": "starved", **self.state()}))
                return out
        if self.status != "running":
            kind = "line_started" if self.status == "scheduled" else "line_resumed"
            self.status = "running"
            out.append((t, kind, self.state()))
        self.progress += self.rate
        if self.progress >= 60:
            self.progress -= 60
            self.produced += 1
            self.busy = False
            if self.produced >= self.plan:
                self.status, self.progress = "complete", 0
                out.append((t + 1, "line_completed", self.state()))
            elif self.progress:
                if self.stock >= self.per_unit:  # carry the minute's remainder into the next module
                    self.stock -= self.per_unit
                    self.busy = True
                else:
                    self.progress = 0
        return out


def _project(ents: dict, supplies: list, faults: list, lid: str = LINE_A) -> dict:
    """Pure projection of line ``lid`` on the same engine: supplies [(ready_min, qty)],
    faults [(down_min, up_min|None)]. Returns line/outbound timing for the demo window."""
    window = ents[_one(ents, "demo_window")]
    line = ents[lid]
    out = ents[_outbound_of(ents, lid)]
    stock_ent = ents[line["consumes"]]
    eng = _Line(line, stock_ent["released"])
    start, end = to_min(window["start"]), to_min(window["end"])
    supply = sorted(supplies)
    cutoff = to_min(out["cutoff"])
    stops, starved, runout, completed, since, i = [], 0, None, None, None, 0
    built_by_cutoff = None
    for t in range(start, end):
        if t == cutoff:
            built_by_cutoff = eng.produced  # finished before the cutoff minute, as the cutoff event counts
        while i < len(supply) and supply[i][0] <= t:
            eng.stock += supply[i][1]
            i += 1
        down = any(d <= t and (u is None or t < u) for d, u in faults)
        if down and not eng.down and eng.status != "complete":
            eng.down, eng.status = True, "down"
            since = t if since is None else since
        elif not down and eng.down:
            eng.down, eng.status = False, "stopped"
        for (et, kind, _p) in eng.tick(t):
            if kind == "line_stopped":
                since, runout = et, runout if runout is not None else et
            elif kind in ("line_resumed", "line_started") and since is not None:
                stops.append((since, et))
                since = None
            elif kind == "line_completed":
                completed = et
        if eng.status == "stopped" and not eng.down:
            starved += 1
    if since is not None:
        stops.append((since, completed or end))
    staged = completed + out["staging_min"] if completed is not None else None
    if staged is not None and staged > end:
        staged = None
    on_time = staged is not None and staged <= cutoff
    if built_by_cutoff is None:
        built_by_cutoff = eng.produced
    return {"runout_at": _opt(runout), "stop_min": sum(b - a for a, b in stops), "starved_min": starved,
            "completed_at": _opt(completed), "staged_at": _opt(staged), "on_time": on_time,
            "short_qty": line["plan_qty"] - eng.produced,
            "short_at_cutoff": 0 if on_time else out["qty"] - built_by_cutoff}


# --------------------------------------------------------------------------- decision-time knowledge

def _known(ents: dict, visible: list, line_id: str = LINE_A):
    """Supply to and faults on ``line_id`` known from entities plus visible events only."""
    held = {e["subject"] for e in visible if e["type"] == "tier1_lot_confirmation"}
    supplies = []
    for lid in _ids(ents, "inbound_load"):
        ld = ents[lid]
        if _line_of_load(ents, lid) != line_id:
            continue
        if ld.get("added_by") and ld["added_by"] not in {e["id"] for e in visible}:
            continue
        if lid in held:
            continue
        mine = [e for e in visible if e["subject"] == lid]
        ready = [e for e in mine if e["type"] == "ready"]
        if ready:
            supplies.append((to_min(ready[0]["t"]), ld["qty"]))
            continue
        svc = ents[ld["service"]]
        delay = sum(e["payload"]["delay_min"] for e in mine if e["type"] == "eta_update")
        eta = to_min(ld["planned_pickup"]) + svc["transit_min"] + delay
        supplies.append((eta + _dock_min(svc), ld["qty"]))
    faults, down = [], None
    for e in visible:
        if e["subject"] != line_id:
            continue
        if e["type"] == "line_down":
            down = to_min(e["t"])
        elif e["type"] == "line_up" and down is not None:
            faults.append((down, to_min(e["t"])))
            down = None
    if down is not None:
        seen = {e["id"] for e in visible}
        planned = [to_min(o["resume_at"]) for o in ents.values()
                   if o["kind"] == "maintenance_order" and o["line"] == line_id and o["added_by"] in seen
                   and to_min(o["approved_at"]) >= down]
        # an approved repair gives its planned restart; otherwise repair time unknown: assume no restart
        faults.append((down, min(planned) if planned else None))
    return supplies, faults


def _shortage(ents: dict, visible: list, lid: str = LINE_A) -> int:
    line = ents[lid]
    supplies, _ = _known(ents, visible, lid)
    have = ents[line["consumes"]]["released"] + sum(q for _, q in supplies)
    return max(0, line["plan_qty"] * line.get("per_unit", 1) - have)


def _response_qty(fx: dict, ents: dict, option: str, shortage: int) -> int:
    resp = fx["responses"][option]
    if "site" in resp:
        site = ents[resp["site"]]
        return min(shortage, max(0, site["on_hand"] - site["reserve"]))  # spare only, never reserve
    return min(shortage, ents[resp["supplier"]]["available_qty"])


def _latest(now, cutoff, proj, ok):
    """Last approval minute in [now, cutoff] whose projection satisfies ``ok``; None if none."""
    lo, hi = now, cutoff
    if lo > hi or not ok(proj(lo)):
        return None
    while lo < hi:  # later approval is never better: binary search the last feasible minute
        mid = (lo + hi + 1) // 2
        lo, hi = (mid, hi) if ok(proj(mid)) else (lo, mid - 1)
    return lo


def _supply_options(fx: dict) -> list:
    return [o for o, r in fx["responses"].items() if not _is_repair(r)]


def _repair_options(fx: dict, line_id: str) -> list:
    return [o for o, r in fx["responses"].items() if _is_repair(r) and r["line"] == line_id]


def _evaluate_repair(fx, ents, visible, option, now, lid: str) -> dict:
    """What approving maintenance ``option`` at ``now`` would achieve for line ``lid``, from visible
    facts only: the open fault clears ``repair_min + verify_min`` after approval."""
    resp = fx["responses"][option]
    if resp["line"] != lid:
        raise ValueError(f"{option} repairs {resp['line']}, not {lid}")
    supplies, faults = _known(ents, visible, lid)
    if not any(u is None for _, u in faults):
        raise ValueError(f"{option}: no open fault is known on {lid}")
    dur = resp["repair_min"] + resp["verify_min"]
    out_id = _outbound_of(ents, lid)

    def proj(a):
        return _project(ents, supplies, [(d, a + dur if u is None else u) for d, u in faults], lid)

    p = proj(now)
    commitments = {out_id: "on_time" if p["on_time"] else ("short" if p["short_qty"] else "late")}
    for cid in _ids(ents, "site_commitment"):  # a repair draws nothing from any site
        site = ents[ents[cid]["site"]]
        commitments[cid] = "kept" if site["on_hand"] >= site["reserve"] else "at_risk"
    for other in sorted(_ids(ents, "line")):  # other lines keep their own known supply and faults
        if other != lid:
            q = _project(ents, *_known(ents, visible, other), other)
            commitments[_outbound_of(ents, other)] = "on_time" if q["on_time"] else "late"
    return {"kind": "line_repair", "order": resp["order_id"], "line": lid, "synthetic": True,
            "repair_min": resp["repair_min"], "verify_min": resp["verify_min"], "duration_min": dur,
            "resume_at": fmt(now + dur), "basis": resp["basis"],
            # the line is already stopped, so no approval time avoids a stop
            "approval_deadlines": {"no_stop": None,
                                   "delivery": _opt(_latest(now, to_min(ents[out_id]["cutoff"]), proj,
                                                            lambda r: r["on_time"]))},
            "projected": p, "commitments": commitments}


def _evaluate(fx, ents, visible, option, now, shortage, lid: str = LINE_A) -> dict:
    """What approving ``option`` at ``now`` would achieve for line ``lid``, from visible facts only."""
    resp = fx["responses"][option]
    svc = ents[resp["service"]]
    qty = _response_qty(fx, ents, option, shortage)
    chain = svc["pickup_after_approval_min"] + svc["transit_min"] + _dock_min(svc)
    supplies, faults = _known(ents, visible, lid)
    out_id = _outbound_of(ents, lid)
    cutoff = to_min(ents[out_id]["cutoff"])

    def proj(a):
        return _project(ents, supplies + ([(a + chain, qty)] if qty else []), faults, lid)

    def latest(ok):
        return _latest(now, cutoff, proj, ok)

    p = proj(now)
    commitments = {out_id: "on_time" if p["on_time"] else ("short" if p["short_qty"] else "late")}
    for cid in _ids(ents, "site_commitment"):
        site = ents[ents[cid]["site"]]
        took = qty if resp.get("site") == ents[cid]["site"] else 0
        commitments[cid] = "kept" if site["on_hand"] - took >= site["reserve"] else "at_risk"
    return {"service": resp["service"], "level": svc["level"], "trailer": resp["trailer"],
            "source": resp.get("supplier") or resp.get("site"), "qty": qty,
            "usable_at": fmt(now + chain) if qty else None,
            "approval_deadlines": {"no_stop": _opt(latest(lambda r: r["starved_min"] == 0)),
                                   "delivery": _opt(latest(lambda r: r["on_time"]))},
            "projected": p, "commitments": commitments}


# --------------------------------------------------------------------------- world simulation

class _World:
    def __init__(self, fx: dict, path: str):
        self.fx, self.path = fx, path
        self.ents = copy.deepcopy(fx["entities"])
        self.window_id = _one(self.ents, "demo_window")
        self.window = self.ents[self.window_id]
        self.start, self.end = to_min(self.window["start"]), to_min(self.window["end"])
        self.lines = {lid: _Line(self.ents[lid], self.ents[self.ents[lid]["consumes"]]["released"])
                      for lid in sorted(_ids(self.ents, "line"))}
        self.events, self.agenda = [], {}
        self.chain, self.held, self.impact_id, self.impact_line = {}, set(), None, None
        self.notices = {}

    # ---- bookkeeping
    def emit(self, t, type_, subject, payload, source):
        if subject not in self.ents:
            raise ValueError(f"event subject {subject!r} is not an entity")
        if t > self.end:
            return None
        eid = f"E{fmt(t).replace(':', '')}-{type_}-{subject}"
        if any(e["id"] == eid for e in self.events):
            raise ValueError(f"duplicate event id {eid}")
        self.events.append({"id": eid, "t": fmt(t), "type": type_, "subject": subject,
                            "source": source, "payload": payload})
        return eid

    def schedule(self, t, type_, fn):
        if t <= self.end:
            self.agenda.setdefault(t, []).append((_RANK[type_], len(self.agenda.get(t, [])), fn))

    def visible(self):
        return list(self.events)  # everything emitted so far has t <= now

    # ---- logistics
    def dispatch(self, lid, pickup):
        ld, svc = self.ents[lid], self.ents[self.ents[lid]["service"]]
        times = {"loaded": pickup, "pickup": pickup, "arrived": pickup + svc["transit_min"]}
        times["received"] = times["arrived"] + svc["receipt_min"]
        times["released"] = times["received"] + svc["release_min"]
        times["ready"] = times["released"] + svc["kit_min"]
        self.chain[lid] = times
        for step, t in times.items():
            self.schedule(t, step, lambda t, s=step, l=lid: self.step(t, l, s))

    def step(self, t, lid, step):
        if self.chain[lid].get(step) != t:
            return  # rescheduled by an ETA update
        ld = self.ents[lid]
        base = {"qty": ld["qty"], "trailer": ld["trailer"]}
        src = self.ents[ld["service"]]["provider"]
        if step == "loaded":
            frm = ld.get("from_site") or ld.get("supplier")
            self.emit(t, "loaded", lid, {**base, "from": frm, "loaded_qty": ld["qty"]}, src)
        elif step == "pickup":
            self.emit(t, "pickup", lid, {**base, "eta": fmt(self.chain[lid]["arrived"])}, src)
        elif step == "arrived":
            self.emit(t, "arrived", lid, {**base, "at": ld["to"]}, src)
        elif step == "received":
            self.emit(t, "received", lid, {**base, "held": lid in self.held}, "WMS")
        elif lid in self.held:
            return  # a held lot is never released or used
        elif step == "released":
            self.emit(t, "released", lid, dict(base), "QMS")
        elif step == "ready":
            line_id = _line_of_load(self.ents, lid)
            self.lines[line_id].stock += ld["qty"]
            self.emit(t, "ready", lid, {**base, "usable_qty": ld["qty"], "stock": self.ents[line_id]["consumes"]},
                      "MES")

    # ---- script injections
    def inject(self, item):
        t = to_min(item["at"])
        if not self.start <= t <= self.end:
            raise ValueError(f"script time {item['at']} outside the demo window")
        handler = getattr(self, "_on_" + item["type"], None)
        if handler is None:
            raise ValueError(f"unknown script type {item['type']!r}")
        self.schedule(t, item["type"] if item["type"] in _RANK else "line_down", lambda t, i=item: handler(t, i))

    def _on_tier2_hold_notice(self, t, it):
        eid = self.emit(t, "tier2_hold_notice", it["supplier"],
                        {"supplier": it["supplier"], "lot": it["lot"], "component": it["component"],
                         "status": "ON_HOLD", "reason": it["reason"]}, it["source"])
        self.notices[it["lot"]] = eid

    def _on_tier1_lot_confirmation(self, t, it):
        ld = self.ents.get(it["load"])
        cid = self.emit(t, "tier1_lot_confirmation", it["load"],
                        {"supplier": it["supplier"], "tier2_lot": it["tier2_lot"], "load": it["load"],
                         "asn": it["asn"], "qty": it["qty"]}, it["source"])
        nid = self.notices.get(it["tier2_lot"])
        if nid is None or ld is None or ld.get("asn") != it["asn"]:
            return  # evidence does not chain: no impact
        self.held.add(it["load"])
        line_id = _line_of_load(self.ents, it["load"])
        vis = self.visible()
        shortage = _shortage(self.ents, vis, line_id)
        supplies, faults = _known(self.ents, vis, line_id)
        wait = _project(self.ents, supplies, faults, line_id)
        options = {o: _evaluate(self.fx, self.ents, vis, o, t, shortage, line_id) for o in _supply_options(self.fx)}
        self._impact(t, line_id, {"cause": "tier2_hold", "load": it["load"], "tier2_lot": it["tier2_lot"],
                                  "asn": it["asn"], "held_qty": min(it["qty"], ld["qty"]), "shortage": shortage,
                                  "runout_at": wait["runout_at"], "no_action": wait, "options": options,
                                  "evidence": [nid, cid]})

    def _on_line_fault(self, t, it):
        line_id = it["line"]
        eng = self.lines[line_id]
        st = eng.state()
        eng.down = True
        if eng.status != "complete":
            eng.status = "down"
        did = self.emit(t, "line_down", line_id, {"state": "DOWN", **st}, it["source"])
        if it.get("clear_at"):
            up = to_min(it["clear_at"])
            self.schedule(up, "line_up", lambda t, i=it: self._line_up(t, i))
        vis = self.visible()
        supplies, faults = _known(self.ents, vis, line_id)
        # Decision-time repair options are offered on every path with this fault, so the chosen
        # response is not revealed before its scripted approval.
        options = {} if it.get("clear_at") else {
            o: _evaluate_repair(self.fx, self.ents, vis, o, t, line_id) for o in _repair_options(self.fx, line_id)}
        self._impact(t, line_id, {"cause": "line_down", "line": line_id, "produced": st["produced"],
                                  "shortage": 0, "no_action": _project(self.ents, supplies, faults, line_id),
                                  "options": options, "evidence": [did]})

    def _line_up(self, t, it, extra=None):
        eng = self.lines[it["line"]]
        eng.down = False
        if eng.status == "down":
            eng.status = "stopped"
        self.emit(t, "line_up", it["line"], {"state": "UP", **eng.state(), **(extra or {})}, it["source"])

    def _on_eta_update(self, t, it):
        lid = it["load"]
        times = self.chain[lid]
        if times["arrived"] <= t:
            raise ValueError("eta_update after arrival")
        old = times["arrived"]
        for step in _CHAIN:
            times[step] += it["delay_min"]
            self.schedule(times[step], step, lambda tt, s=step, l=lid: self.step(tt, l, s))
        eid = self.emit(t, "eta_update", lid, {"trailer": self.ents[lid]["trailer"], "planned_eta": fmt(old),
                                               "new_eta": fmt(times["arrived"]), "delay_min": it["delay_min"],
                                               "reason": it["reason"]}, it["source"])
        line_id = _line_of_load(self.ents, lid)
        vis = self.visible()
        supplies, faults = _known(self.ents, vis, line_id)
        wait = _project(self.ents, supplies, faults, line_id)
        self._impact(t, line_id, {"cause": "inbound_delay", "load": lid, "delay_min": it["delay_min"],
                                  "shortage": _shortage(self.ents, vis, line_id), "runout_at": wait["runout_at"],
                                  "no_action": wait, "options": {}, "evidence": [eid]})

    def _impact(self, t, line_id, payload):
        self.impact_id = self.emit(t, "impact_derived", line_id, payload, "FLOWSTATE")
        self.impact_line = line_id

    def _on_approval(self, t, it):
        if self.impact_id is None:
            raise ValueError("approval before any impact is known")
        option = it["option"]
        if option not in self.fx["responses"]:
            raise ValueError(f"unknown response {option!r}")
        resp = self.fx["responses"][option]
        if _is_repair(resp):
            return self._approve_repair(t, option, resp)
        line_id = self.impact_line
        vis = self.visible()
        ev = _evaluate(self.fx, self.ents, vis, option, t, _shortage(self.ents, vis, line_id), line_id)
        lid = resp["load_id"]
        if lid in self.ents:
            raise ValueError(f"{lid} already exists")
        _require_move(self.ents, resp["service"], resp["trailer"], ev["qty"], f"{option} ({lid})")
        svc = self.ents[resp["service"]]
        pickup = t + svc["pickup_after_approval_min"]
        aid = f"E{fmt(t).replace(':', '')}-approval-{lid}"
        line = self.ents[line_id]
        ent = {"kind": "inbound_load", "role": resp["role"], "part": self.ents[line["consumes"]]["part"],
               "qty": ev["qty"], "service": resp["service"], "trailer": resp["trailer"],
               "to": line["site"], "planned_pickup": fmt(pickup), "added_by": aid}
        if "supplier" in resp:
            sup = self.ents[resp["supplier"]]
            ent.update(supplier=resp["supplier"], tier2_lot=sup["lot"], approved=sup["approved"],
                       proven=sup["proven"])
        else:
            ent.update(from_site=resp["site"], tier2_lot=None, approved=True, proven=True)
        self.ents[lid] = ent
        self.emit(t, "approval", lid, {"option": option, "scripted": True, "simulation_only": True,
                                       "line": line_id, "qty": ev["qty"], "service": resp["service"],
                                       "usable_at": ev["usable_at"],
                                       "approval_deadlines": ev["approval_deadlines"],
                                       "projected": ev["projected"], "commitments": ev["commitments"],
                                       "evidence": [self.impact_id]}, "SCRIPTED_APPROVER")
        self.emit(t, "booked", lid, {"qty": ev["qty"], "service": resp["service"], "trailer": resp["trailer"],
                                     "pickup_at": fmt(pickup)}, svc["provider"])
        self.dispatch(lid, pickup)

    def _approve_repair(self, t, option, resp):
        """Scripted approval of a synthetic maintenance repair on the faulted line. Adds one
        maintenance order entity; the line comes back up when repair and verification end."""
        line_id = resp["line"]
        if self.impact_line != line_id or not self.lines[line_id].down:
            raise ValueError(f"{option}: no known fault on {line_id} to repair")
        vis = self.visible()
        ev = _evaluate_repair(self.fx, self.ents, vis, option, t, line_id)
        oid = resp["order_id"]
        if oid in self.ents:
            raise ValueError(f"{oid} already exists")
        aid = f"E{fmt(t).replace(':', '')}-approval-{oid}"
        self.ents[oid] = {"kind": "maintenance_order", "line": line_id, "synthetic": True,
                          "repair_min": resp["repair_min"], "verify_min": resp["verify_min"],
                          "approved_at": fmt(t), "resume_at": ev["resume_at"], "basis": resp["basis"],
                          "added_by": aid}
        self.emit(t, "approval", oid, {"option": option, "kind": "line_repair", "scripted": True,
                                       "simulation_only": True, "synthetic": True, "line": line_id,
                                       "repair_min": resp["repair_min"], "verify_min": resp["verify_min"],
                                       "resume_at": ev["resume_at"],
                                       "approval_deadlines": ev["approval_deadlines"],
                                       "projected": ev["projected"], "commitments": ev["commitments"],
                                       "evidence": [self.impact_id]}, "SCRIPTED_APPROVER")
        up = to_min(ev["resume_at"])
        self.schedule(up, "line_up", lambda tt: self._line_up(
            tt, {"line": line_id, "source": f"PLC-{line_id}"}, {"maintenance_order": oid}))

    # ---- outbound (one per line / work order)
    def _staging(self, t, oid):
        self.emit(t, "staging_started", oid, {"qty": self.ents[oid]["qty"]}, "WMS")
        staged = t + self.ents[oid]["staging_min"]
        self.schedule(staged, "staged", lambda tt: self.emit(
            tt, "staged", oid, {"qty": self.ents[oid]["qty"], "trailer": self.ents[oid]["trailer"]}, "WMS"))

    def _cutoff(self, t, oid):
        out = self.ents[oid]
        produced = self.built_at_minute_start[out["line"]]  # as the snapshot at this minute counts
        staged = next((e for e in self.events if e["type"] == "staged" and e["subject"] == oid), None)
        self.emit(t, "cutoff", oid,
                  {"staged": staged is not None, "produced": produced, "qty": out["qty"],
                   "short_at_cutoff": out["qty"] - produced if staged is None else 0,
                   "evidence": [staged["id"]] if staged else []}, "SIM_CLOCK")

    # ---- run
    def run(self):
        script = []
        for item in self.fx["paths"][self.path]:
            script.extend(self.fx["scripts"][item] if isinstance(item, str) else [item])
        self.emit(self.start, "window_open", self.window_id,
                  {"start": self.window["start"], "end": self.window["end"]}, "SIM_CLOCK")
        for lid in _ids(self.ents, "inbound_load"):
            self.dispatch(lid, to_min(self.ents[lid]["planned_pickup"]))
        for it in script:
            self.inject(it)
        for line_id in self.lines:
            oid = _outbound_of(self.ents, line_id)
            self.schedule(to_min(self.ents[oid]["cutoff"]), "cutoff", lambda t, o=oid: self._cutoff(t, o))
        for t in range(self.start, self.end + 1):
            self.built_at_minute_start = {k: v.produced for k, v in self.lines.items()}
            items = sorted(self.agenda.pop(t, []), key=lambda x: (x[0], x[1]))
            for rank, _, fn in items:
                if rank < _LINE_TICK_RANK:
                    fn(t)
            if t < self.end:
                for line_id, eng in self.lines.items():
                    for (et, kind, payload) in eng.tick(t):
                        self.emit(et, kind, line_id, payload, f"PLC-{line_id}")
                        if kind == "line_completed":
                            self.schedule(et, "staging_started",
                                          lambda tt, o=_outbound_of(self.ents, line_id): self._staging(tt, o))
            for rank, _, fn in items:
                if rank >= _LINE_TICK_RANK:
                    fn(t)
            # items scheduled for this same minute while running (e.g. zero-length steps)
            late = self.agenda.pop(t, [])
            for _, _, fn in sorted(late, key=lambda x: (x[0], x[1])):
                fn(t)
        self.emit(self.end, "window_close", self.window_id,
                  {"produced": {k: v.produced for k, v in self.lines.items()},
                   "line_status": {k: v.status for k, v in self.lines.items()}}, "SIM_CLOCK")
        self.events.sort(key=lambda e: (e["t"], _RANK[e["type"]], e["subject"]))
        return self.events


def replay(path: str) -> dict:
    """Replay one path of the shared world (or a virtual-plant S1 path). Deterministic; simulation only."""
    if isinstance(path, str) and path in VP_PATHS:
        return _vp_replay(path)
    if not isinstance(path, str) or path not in ALL_PATHS:
        raise ValueError(f"path must be one of {ALL_PATHS + VP_PATHS}, got {path!r}")
    fx = _load_fixture()
    w = _World(fx, path)
    events = w.run()
    result = {"world": WORLD, "path": path, "synthetic": True, "start": w.window["start"], "end": w.window["end"],
              "entities": w.ents, "events": events, "writes": []}
    result["line_outcomes"] = {lid: _outcome(result, lid) for lid in sorted(w.lines)}
    result["outcome"] = result["line_outcomes"][LINE_A]  # the recovery story is told on Line A
    return result


# --------------------------------------------------------------------------- virtual-plant S1 (D-023)
#
# Reconciles the shared-world replay with the virtual-plant S1 ground truth. Inputs come from
# plant/virtual-plant.json only (meta, plant shift, cells, routings, changeovers, BOM, inventory,
# WIP, shipment, sequence slots, and the S1 trigger, shipment id, staging_min and kitting_min).
# The S1 answer-key fields (ready, slack, timeline, approval deadline, status counts, proposed
# allocation, binding component, sensitivity, not_assumed) and per-slot status/proposed labels
# are never read. Rules:
# * A slot with a serial is built (MES released); every other slot must be built by its cell.
# * A cell faulted at the snapshot stays down (no restart is known); its unbuilt slots are at risk.
# * Reroute only to a cell with a *qualified* routing for the SKU, the routing's fixtures on that
#   cell and enough vent-certified operators. Material for rerouted work is the released BOM
#   drawn from warehouse ``available`` stock only (on_hand - quarantine - reserved): QMS-held
#   quarantine, stock reserved for other shipments, and the faulted cell's WIP and issued kits are
#   never used. The cell's own planned work runs first; rerouted work is appended after it and
#   starts once its kits are picked (approval + kitting_min). The 866 sequence is never rewritten.
# * Every family changeover is a positive whole number of minutes (minimum 1); 0 or invalid is rejected.
# * ``in_sequence`` is claimed only after the 866 order is checked against slot order: the shipment's
#   ``oem_sequence`` if present, else one common prefix with numbers rising by 1 per slot.
# * No automatic partial shipment: staging starts only when every slot is built.
# * Simulation only: the scripted approval adds one ``reroute_plan`` entity; writes stay [];
#   no departure, reservation, MES or WMS write is simulated.

_VP_SCENARIO = "S1_machine_down"
_VP_FAULT = {"type": "cell_fault", "trigger": _VP_SCENARIO}
_VP_APPROVE = {"type": "approval", "at": "08:20", "option": "reroute", "source": "SCRIPTED_APPROVER"}
# Synthetic +7 min sensitivity: stated by the script, never read from the fixture's answer key.
_VP_SETUP_DELAY = {"type": "setup_delay", "cell": "CELL-B", "to_family": "PREM", "add_min": 7,
                   "reason": "added setup or first-off quality minutes (synthetic script)", "source": "PLC-B"}
_VP_SCRIPTS = {"s1_normal": (), "s1_no_action": (_VP_FAULT,), "s1_reroute": (_VP_FAULT, _VP_APPROVE),
               "s1_reroute_late": (_VP_FAULT, _VP_APPROVE, _VP_SETUP_DELAY)}
_VP_RANK = {"window_open": 0, "line_down": 2, "setup_delay": 2, "impact_derived": 3, "approval": 4,
            "kitting_started": 5, "kits_ready": 6, "line_completed": 7, "changeover_started": 8,
            "changeover_done": 9, "line_started": 10, "staging_started": 14, "staged": 15, "cutoff": 16,
            "window_close": 17}
_VP_CHANGEOVER = re.compile(r"CHANGEOVER_([A-Z]+)_TO_([A-Z]+)")


def _family(sku: str) -> str:
    return sku.rsplit("-", 1)[1]


def _ceil_div(a: int, b: int) -> int:
    return -(-a // b)


def _is_int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _vp_load_slots(vp: dict, ship: dict) -> list:
    """The shipment's slots, validated against the fixture's rack type, load order, lane and trailer.

    Rejects (ValueError) rather than ever staging a load that is not provably in sequence:
    every slot in ``slot_range`` exactly once (integers), each (rack, position) used once,
    position n = nth slot of its rack block in ``racks_in_load_order``, and the racks fit the
    dock lane and the trailer's ``capacity_racks``."""
    sid = ship["id"]
    rng = ship.get("slot_range")
    if not (isinstance(rng, list) and len(rng) == 2 and all(map(_is_int, rng)) and rng[0] <= rng[1]):
        raise ValueError(f"{sid}: slot coverage: slot_range {rng!r} is not two ascending integers")
    lo, hi = rng
    nums = [s.get("slot") for s in vp["sequence_slots"]]
    bad = [n for n in nums if not _is_int(n)]
    if bad:
        raise ValueError(f"{sid}: slot coverage: non-integer slot numbers {bad!r}")
    slots = sorted((s for s in vp["sequence_slots"] if lo <= s["slot"] <= hi), key=lambda s: s["slot"])
    mine = [s["slot"] for s in slots]
    if mine != list(range(lo, hi + 1)):
        dup = sorted({n for n in mine if mine.count(n) > 1})
        missing = sorted(set(range(lo, hi + 1)) - set(mine))
        raise ValueError(f"{sid}: slot coverage: duplicate {dup}, missing {missing} in {lo}..{hi}")
    _vp_check_oem_sequence(sid, ship, slots)
    per_rack = vp["racks"]["type"]["positions"]
    if not _is_int(per_rack) or per_rack < 1:
        raise ValueError(f"rack position: rack type positions {per_rack!r} is not a positive integer")
    seen = set()
    for s in slots:
        pos = s.get("position")
        if not _is_int(pos) or not 1 <= pos <= per_rack:
            raise ValueError(f"{sid}: rack position: slot {s['slot']} position {pos!r} not in 1..{per_rack}")
        if (s["rack"], pos) in seen:
            raise ValueError(f"{sid}: rack position: {s['rack']}/{pos} used twice (slot {s['slot']})")
        seen.add((s["rack"], pos))
    order = ship["racks_in_load_order"]
    need = _ceil_div(len(slots), per_rack)
    if len(order) != need or len(set(order)) != len(order):
        raise ValueError(f"{sid}: load order: {order!r} must list {need} distinct racks")
    pool = set(vp["racks"]["pool"])
    if not set(order) <= pool:
        raise ValueError(f"{sid}: load order: racks {sorted(set(order) - pool)} not in the rack pool")
    for k, s in enumerate(slots):
        want = (order[k // per_rack], k % per_rack + 1)
        if (s["rack"], s["position"]) != want:
            raise ValueError(f"{sid}: load order: slot {s['slot']} is {s['rack']}/{s['position']}, "
                             f"expected {want[0]}/{want[1]}")
    trailer = next((t for t in vp.get("trailers", []) if t["id"] == ship["trailer"]), None)
    if trailer is None:
        raise ValueError(f"{sid}: trailer {ship['trailer']!r} is not in the fixture's trailers")
    lane = next((d for d in vp.get("dock_lanes", []) if d["id"] == ship["dock_lane"]), None)
    if lane is None:
        raise ValueError(f"{sid}: capacity: dock lane {ship['dock_lane']!r} is not in the fixture")
    for what, cap in ((f"trailer {trailer['id']}", trailer["capacity_racks"]),
                      (f"dock lane {lane['id']}", lane["capacity_racks"])):
        if not _is_int(cap) or cap < need:
            raise ValueError(f"{sid}: capacity: {what} holds {cap!r} racks, load needs {need}")
    return slots


_VP_OEM_SEQ = re.compile(r"([A-Z][A-Z0-9]*)-([0-9]+)")


def _vp_check_oem_sequence(sid: str, ship: dict, slots: list) -> None:
    """The 866 order must match slot order, or the load is rejected (``in_sequence`` is a claim).

    If the shipment carries an authoritative ``oem_sequence`` list, the slots' ``oem_seq`` must equal
    it in slot order. Otherwise the documented synthetic format applies (docs/virtual-plant.md:
    slots 1-36 = ``NRM-48301``...``NRM-48336``): every slot has ``<PREFIX>-<number>``, one common
    prefix, and the numbers rise by exactly 1 per slot. No particular IDs are assumed."""
    got = [s.get("oem_seq") for s in slots]
    auth = ship.get("oem_sequence")
    if auth is not None:
        if got != auth:
            raise ValueError(f"{sid}: oem sequence: slot oem_seq order differs from the shipment's oem_sequence")
        return
    parsed = [_VP_OEM_SEQ.fullmatch(x) if isinstance(x, str) else None for x in got]
    for s, mt in zip(slots, parsed):
        if mt is None:
            raise ValueError(f"{sid}: oem sequence: slot {s['slot']} oem_seq {s.get('oem_seq')!r} "
                             f"is not <PREFIX>-<number>")
    prefix, first = parsed[0][1], int(parsed[0][2])
    for k, (s, mt) in enumerate(zip(slots, parsed)):
        if mt[1] != prefix or int(mt[2]) != first + k:
            raise ValueError(f"{sid}: oem sequence: slot {s['slot']} is {s['oem_seq']!r}, "
                             f"expected {prefix}-{first + k}")


def _vp_check_changeovers(vp: dict) -> None:
    """Every family changeover (``X->Y``, X != Y) of every cell is a positive whole number of
    minutes (minimum 1). A 0-minute setup would put a setup delay in the approval's own minute,
    ahead of the approval it cites, so it is rejected before any schedule or staging."""
    for cid in sorted(c["id"] for c in vp["cells"]):
        for key, mins in vp["changeovers"].get(cid, {}).items():
            frm, _, to = key.partition("->")
            if frm != to and (not _is_int(mins) or mins < 1):
                raise ValueError(f"changeover {cid} {key}: {mins!r} is not a positive whole number of minutes")


def _vp_model(vp: dict) -> dict:
    """Plain inputs from the virtual-plant fixture (fresh parse per replay)."""
    s1 = vp["scenarios"][_VP_SCENARIO]
    ship = next(s for s in vp["shipments"] if s["id"] == s1["shipment"])
    slots = _vp_load_slots(vp, ship)
    _vp_check_changeovers(vp)
    min_crew = vp.get("labor", {}).get("per_cell_operators")
    if not _is_int(min_crew) or min_crew < 1:
        raise ValueError(f"labor.per_cell_operators {min_crew!r}: the documented crew minimum is required")
    stock = {}
    for rec in vp["inventory"]["records"]:
        free = rec["on_hand"] - rec["quarantine"] - rec["reserved"]
        if free != rec["available"] or free < 0:
            raise ValueError(f"{rec['component']}: on_hand != quarantine + reserved + available")
        stock[rec["component"]] = {k: rec[k] for k in ("on_hand", "quarantine", "reserved", "available")}
    cells = {c["id"]: c for c in vp["cells"]}
    family0 = {}
    for cid, c in cells.items():
        m = _VP_CHANGEOVER.fullmatch(c.get("status_at_snapshot") or "")
        wip = [w["sku"] for w in vp["wip"] if w["cell"] == cid]
        family0[cid] = m[1] if m else (_family(wip[0]) if wip else None)
    return {"start": vp["meta"]["snapshot_at"], "end": vp["plant"]["shift"]["end"], "ship": ship,
            "slots": slots, "cells": cells, "family0": family0, "stock": stock, "bom": vp["bom"],
            "min_crew": min_crew,
            "routings": vp["routings"], "changeovers": vp["changeovers"], "wip": vp["wip"],
            "fixtures": {f["id"]: f for f in vp["fixtures"]}, "trigger": s1["trigger"],
            "staging_min": s1["staging_min"], "kitting_min": s1["kitting"]["kitting_min"]}


def _vp_routing(m, sku, cell):
    """The qualified routing for ``sku`` on ``cell`` that the cell can staff and equip, else None.

    Staffing: every routing is balanced for ``labor.per_cell_operators`` (5) operators minimum,
    so a cell below it runs nothing (docs/virtual-plant.md); premium also needs its vent-certified
    operators."""
    c = m["cells"][cell]
    if _vp_crew_gap(m, cell):
        return None
    for r in m["routings"]:
        if (r["sku"], r["cell"], r["qualification"]) != (sku, cell, "qualified"):
            continue
        if r["vent_certified_required"] > c["vent_certified_operators"]:
            continue
        if not all(m["fixtures"].get(f, {}).get("cell") == cell for f in r["fixtures"]):
            continue
        return r
    return None


def _vp_crew_gap(m, cell):
    """Why ``cell`` cannot be staffed for any routing, else None."""
    crew = m["cells"][cell]["crew_operators"]
    if not _is_int(crew) or crew < m["min_crew"]:
        return (f"{cell} has {crew!r} operators, below the {m['min_crew']}-operator minimum "
                f"(labor.per_cell_operators)")
    return None


def _group(slots):
    """Consecutive-SKU blocks in slot order: [(sku, [slot, ...])]."""
    out = {}
    for s in slots:
        out.setdefault(s["sku"], []).append(s["slot"])
    return list(out.items())


def _vp_blocks(m, down, reroute, approval_at):
    """Per-cell work blocks: planned unbuilt slots first, then rerouted slots gated by kitting."""
    blocks = {}
    for cid in sorted(m["cells"]):
        if cid in down:
            continue
        mine = [s for s in m["slots"] if s["serial"] is None and s["planned_cell"] == cid]
        blocks[cid] = [{"sku": sku, "slots": sl, "kits_at": None, "routing": _vp_routing(m, sku, cid)}
                       for sku, sl in _group(mine)]
        for b in blocks[cid]:
            if b["routing"] is None:
                gap = _vp_crew_gap(m, cid)
                raise ValueError(f"{cid}: no qualified, staffed routing for planned {b['sku']}"
                                 + (f": {gap}" if gap else ""))
    if reroute and approval_at is not None:
        if not reroute["feasible"]:
            raise ValueError("reroute is not feasible: " + "; ".join(reroute["problems"]))
        for mv in reroute["moves"]:
            # Setup for rerouted work may start only once it is approved; production needs the kits.
            blocks[mv["to"]].append({"sku": mv["sku"], "slots": list(mv["slots"]),
                                     "setup_from": approval_at, "kits_at": approval_at + m["kitting_min"],
                                     "routing": _vp_routing(m, mv["sku"], mv["to"])})
    return blocks


def _vp_schedule(m, blocks, delays):
    """Segments per cell on one minute clock from the snapshot. ``delays`` {(cell, to_family): min}."""
    t0 = to_min(m["start"])
    sched = {}
    for cid, bl in blocks.items():
        fam, t, segs = m["family0"][cid], t0, []
        for b in bl:
            f = _family(b["sku"])
            if fam is not None and fam != f:
                if b.get("setup_from") is not None:
                    t = max(t, b["setup_from"])
                co = m["changeovers"][cid][f"{fam}->{f}"]
                add = delays.get((cid, f), 0)
                segs.append({"kind": "changeover", "from": fam, "to": f, "start": t, "planned_end": t + co,
                             "end": t + co + add, "added_min": add})
                t += co + add
            start = t if b["kits_at"] is None else max(t, b["kits_at"])
            cyc = b["routing"]["effective_cycle_s"]
            end = start + _ceil_div(len(b["slots"]) * cyc, 60)
            segs.append({"kind": "run", "sku": b["sku"], "qty": len(b["slots"]), "slots": b["slots"],
                         "routing": b["routing"]["id"], "cycle_s": cyc, "start": start, "end": end})
            t, fam = end, f
        sched[cid] = segs
    return sched


def _vp_project(m, down, reroute=None, approval_at=None, delays=None) -> dict:
    """Shipment readiness from the derived cell schedule. Built-by-cutoff counts whole modules."""
    sched = _vp_schedule(m, _vp_blocks(m, down, reroute, approval_at), delays or {})
    qty, cutoff = len(m["slots"]), to_min(m["ship"]["cutoff"])
    released = sum(1 for s in m["slots"] if s["serial"] is not None)
    runs = [g for segs in sched.values() for g in segs if g["kind"] == "run"]
    covered = released + sum(g["qty"] for g in runs)
    by_cutoff = released + sum(min(g["qty"], max(0, (cutoff - g["start"]) * 60 // g["cycle_s"])) for g in runs)
    all_built = max((g["end"] for g in runs), default=to_min(m["start"])) if covered == qty else None
    ready = None if all_built is None else all_built + m["staging_min"]
    on_time = ready is not None and ready <= cutoff
    return {"ready_at": _opt(ready), "on_time": on_time,
            "slack_min": None if ready is None else cutoff - ready,
            "built_by_cutoff": by_cutoff, "unbuilt_at_cutoff": qty - by_cutoff,
            "staged_by_cutoff": on_time, "short_qty": qty - covered,
            "automatic_partial_shipment": False,
            "schedule": {cid: [{**{k: v for k, v in g.items() if k not in ("start", "end", "planned_end")},
                                "start": fmt(g["start"]), "end": fmt(g["end"])} for g in segs]
                         for cid, segs in sched.items()},
            "_sched": sched, "_all_built": all_built, "_ready": ready}


def _public(p: dict) -> dict:
    return {k: v for k, v in p.items() if not k.startswith("_")}


def _vp_reroute_option(m, down) -> dict:
    """Reroute the down cells' unbuilt slots to qualified cells, with released BOM from available stock."""
    at_risk = [s for s in m["slots"] if s["serial"] is None and s["planned_cell"] in down]
    moves, problems = [], []
    for sku, sl in _group(at_risk):
        targets = [c for c in sorted(m["cells"]) if c not in down and _vp_routing(m, sku, c)]
        if not targets:
            gaps = [g for g in (_vp_crew_gap(m, c) for c in sorted(m["cells"]) if c not in down) if g]
            problems.append(f"no qualified, staffed routing for {sku} outside {sorted(down)}"
                            + (f" ({'; '.join(gaps)})" if gaps else ""))
            continue
        frm = sorted({s["planned_cell"] for s in at_risk if s["sku"] == sku})
        moves.append({"sku": sku, "slots": sl, "from": frm[0] if len(frm) == 1 else frm, "to": targets[0],
                      "routing": _vp_routing(m, sku, targets[0])["id"]})
    need = {}
    for mv in moves:
        for line in m["bom"][mv["sku"]]:
            need[line["component"]] = need.get(line["component"], 0) + line["qty"] * len(mv["slots"])
    comps = {}
    for c, n in need.items():
        st = m["stock"].get(c, {"available": 0, "quarantine": 0, "reserved": 0})
        comps[c] = {"need": n, "available": st["available"], "remaining": st["available"] - n,
                    "held_excluded": st["quarantine"], "reserved_excluded": st["reserved"]}
        if n > st["available"]:
            problems.append(f"{c}: need {n}, available {st['available']} (held and reserved stock not used)")
    binding = min(comps, key=lambda c: (comps[c]["remaining"], c)) if comps else None
    excluded = sorted(w["id"] for w in m["wip"] if w["cell"] in down)
    return {"option": "reroute", "feasible": not problems, "problems": problems, "moves": moves,
            "at_risk_slots": [s["slot"] for s in at_risk], "components": comps,
            "binding_component": binding, "excluded_wip_and_kits": excluded,
            "simulation_only": True, "writes": []}


def _vp_deadlines(m, down, option, now) -> dict:
    cutoff = to_min(m["ship"]["cutoff"])
    base = _vp_project(m, down, option, now)

    def proj(a):
        return _vp_project(m, down, option, a)
    return {"no_delay": _opt(_latest(now, cutoff, proj, lambda p: p["_ready"] == base["_ready"])),
            "delivery": _opt(_latest(now, cutoff, proj, lambda p: p["on_time"]))}


class _VPWorld:
    def __init__(self, vp: dict, path: str):
        self.m, self.path = _vp_model(vp), path
        m = self.m
        self.start, self.end = to_min(m["start"]), to_min(m["end"])
        self.window_id = "WINDOW-S1"
        ship = m["ship"]
        self.ship_id = ship["id"]
        self.ents = {
            self.window_id: {"kind": "demo_window", "start": m["start"], "end": m["end"], "synthetic": True,
                             "source": "plant/virtual-plant.json"},
            **{cid: {"kind": "cell", **{k: c[k] for k in ("plc", "eol_fixture", "nutrunner", "crew_operators",
                                                          "vent_certified_operators", "effective_cycle_s")}}
               for cid, c in sorted(m["cells"].items())},
            "WH-SM": {"kind": "stock", "records": copy.deepcopy(m["stock"])},
            self.ship_id: {"kind": "outbound_load", "qty": len(m["slots"]), "cutoff": ship["cutoff"],
                           "trailer": ship["trailer"], "dock_lane": ship["dock_lane"], "oem": ship["oem"],
                           "staging_min": m["staging_min"],
                           "slots": [{k: s[k] for k in ("slot", "oem_seq", "sku", "rack", "position",
                                                        "planned_cell", "serial")} for s in m["slots"]]},
        }
        self.events = []
        self.down, self.option, self.approval_at, self.delays = set(), None, None, {}
        self.impact_id, self.approval_id, self.plan_id = None, None, None

    def emit(self, t, type_, subject, payload, source):
        if subject not in self.ents:
            raise ValueError(f"event subject {subject!r} is not an entity")
        eid = f"E{fmt(t).replace(':', '')}-{type_}-{subject}"
        if any(e["id"] == eid for e in self.events):
            raise ValueError(f"duplicate event id {eid}")
        self.events.append({"id": eid, "t": fmt(t), "type": type_, "subject": subject, "source": source,
                            "payload": payload})
        return eid

    def project(self):
        return _vp_project(self.m, self.down, self.option, self.approval_at, self.delays)

    # ---- script handlers (decision-time: each sees only what is already known)
    def _on_cell_fault(self, it):
        trig = self.m["trigger"]
        t, cell = to_min(trig["at"]), trig["cell"]
        if t != self.start:
            raise ValueError("the S1 fault must be at the snapshot time")
        self.down.add(cell)
        held = sorted(w["id"] for w in self.m["wip"] if w["cell"] == cell)
        did = self.emit(t, "line_down", cell, {"state": "DOWN", "asset": trig["asset"], "cause": trig["cause"],
                                               "cmms_work_order": trig["cmms_work_order"],
                                               "restart_known": False, "wip_not_usable": held},
                        self.m["cells"][cell]["plc"])
        no_action = self.project()
        opt = _vp_reroute_option(self.m, self.down)
        # An infeasible option gets no forecast and no deadlines: there is nothing to approve.
        feasible = opt["feasible"]
        options = {"reroute": {**opt,
                               "projected": _public(_vp_project(self.m, self.down, opt, t)) if feasible else None,
                               "approval_deadlines": _vp_deadlines(self.m, self.down, opt, t) if feasible else None}}
        self.impact_id = self.emit(t, "impact_derived", self.ship_id,
                                   {"cause": "cell_down", "cell": cell, "shipment": self.ship_id,
                                    "at_risk_slots": opt["at_risk_slots"], "no_action": _public(no_action),
                                    "options": options, "evidence": [did]}, "FLOWSTATE")
        return t

    def _on_approval(self, it):
        t = to_min(it["at"])
        if self.impact_id is None:
            raise ValueError("approval before any impact is known (D-004)")
        opt = _vp_reroute_option(self.m, self.down)
        if not opt["feasible"]:
            raise ValueError("reroute is not feasible: " + "; ".join(opt["problems"]))
        no_action = _public(self.project())
        deadlines = _vp_deadlines(self.m, self.down, opt, t)
        self.plan_id = f"RRT-{self.ship_id}"
        aid = f"E{fmt(t).replace(':', '')}-approval-{self.plan_id}"
        self.ents[self.plan_id] = {"kind": "reroute_plan", "shipment": self.ship_id, "simulation_only": True,
                                   "moves": copy.deepcopy(opt["moves"]),
                                   "components": {c: v["need"] for c, v in opt["components"].items()},
                                   "component_source": "WH-SM available", "approved_at": fmt(t),
                                   "added_by": aid, "writes": []}
        self.option, self.approval_at = opt, t
        proj = _public(self.project())
        self.approval_id = self.emit(t, "approval", self.plan_id, {
            "option": "reroute", "scripted": True, "simulation_only": True, "writes": [],
            "moves": opt["moves"], "binding_component": opt["binding_component"],
            "approval_deadlines": deadlines, "projected": proj, "no_action": no_action,
            "evidence": [self.impact_id]}, it["source"])
        kits = sum(len(mv["slots"]) for mv in opt["moves"])
        self.emit(t, "kitting_started", self.plan_id, {"kits": kits, "from": "WH-SM", "simulation_only": True}, "MES")
        self.emit(t + self.m["kitting_min"], "kits_ready", self.plan_id, {"kits": kits}, "MES")
        return t

    def _on_setup_delay(self, it):
        """Scripted extra changeover minutes on an approved plan, reported when the changeover
        should have ended; FlowState re-derives readiness. It shows the miss; it picks no response."""
        cell, to, add = it["cell"], it["to_family"], it["add_min"]
        if self.approval_id is None:
            raise ValueError("setup_delay scripts apply to an approved reroute")
        seg = next((g for g in self.project()["_sched"].get(cell, [])
                    if g["kind"] == "changeover" and g["to"] == to), None)
        if seg is None:
            raise ValueError(f"no {to} changeover on {cell} in the approved plan")
        t = seg["planned_end"]
        if t < self.approval_at:  # setup is bound to the approval, so this would cite the future
            raise ValueError(f"setup_delay at {fmt(t)} precedes the {fmt(self.approval_at)} approval")
        self.delays[(cell, to)] = self.delays.get((cell, to), 0) + add
        did = self.emit(t, "setup_delay", cell, {"to": to, "add_min": add, "reason": it["reason"],
                                                 "planned_end": fmt(t), "new_end": fmt(t + add)}, it["source"])
        self.emit(t, "impact_derived", self.ship_id,
                  {"cause": "setup_delay", "cell": cell, "shipment": self.ship_id,
                   "projected": _public(self.project()), "needs_human_decision": True,
                   "evidence": [did, self.approval_id]}, "FLOWSTATE")
        return t

    # ---- run
    def run(self):
        self.emit(self.start, "window_open", self.window_id, {"start": self.m["start"], "end": self.m["end"]},
                  "SIM_CLOCK")
        for it in _VP_SCRIPTS[self.path]:
            getattr(self, "_on_" + it["type"])(it)
        final = self.project()
        for cid, segs in sorted(final["_sched"].items()):
            src = self.m["cells"][cid]["plc"]
            for g in segs:
                if g["kind"] == "changeover":
                    self.emit(g["start"], "changeover_started", cid, {"from": g["from"], "to": g["to"]}, src)
                    self.emit(g["end"], "changeover_done", cid, {"from": g["from"], "to": g["to"],
                                                                 "added_min": g["added_min"]}, src)
                else:
                    info = {k: g[k] for k in ("sku", "qty", "slots", "routing", "cycle_s")}
                    self.emit(g["start"], "line_started", cid, info, src)
                    self.emit(g["end"], "line_completed", cid, info, src)
        cutoff = to_min(self.m["ship"]["cutoff"])
        qty = len(self.m["slots"])
        staged_id = stg_id = None
        if final["_all_built"] is not None:
            stg_id = self.emit(final["_all_built"], "staging_started", self.ship_id, {"qty": qty}, "WMS")
            staged_id = self.emit(final["_ready"], "staged", self.ship_id,
                                  {"qty": qty, "in_sequence": True, "trailer": self.m["ship"]["trailer"],
                                   "racks": self.m["ship"]["racks_in_load_order"]}, "WMS")
        staged = final["on_time"]
        built, unbuilt = final["built_by_cutoff"], final["unbuilt_at_cutoff"]
        readiness = "staged" if staged else ("staging_incomplete" if unbuilt == 0 else "unbuilt")
        self.emit(cutoff, "cutoff", self.ship_id, {
            "staged": staged, "qty": qty, "built": built, "unbuilt_at_cutoff": unbuilt,
            "short_at_cutoff": unbuilt, "readiness": readiness, "departure": "not simulated",
            "automatic_partial_shipment": False,
            "evidence": [staged_id] if staged else ([stg_id] if stg_id and final["_all_built"] <= cutoff else [])},
            "SIM_CLOCK")
        self.emit(self.end, "window_close", self.window_id, {"built": qty - final["short_qty"], "qty": qty},
                  "SIM_CLOCK")
        self.events.sort(key=lambda e: (to_min(e["t"]), _VP_RANK[e["type"]]))
        return final


def _load_vp() -> dict:
    return json.loads(VIRTUAL_PLANT_PATH.read_text(encoding="utf-8"))


def _vp_replay(path: str) -> dict:
    w = _VPWorld(_load_vp(), path)
    final = w.run()
    result = {"world": VP_WORLD, "path": path, "synthetic": True, "start": w.m["start"], "end": w.m["end"],
              "entities": w.ents, "events": w.events, "writes": []}
    result["outcome"] = _vp_outcome(result)
    return result


def _vp_outcome(result: dict) -> dict:
    """Derived from events only."""
    ev = result["events"]
    ship_id = next(i for i, e in result["entities"].items() if e["kind"] == "outbound_load")
    ship = result["entities"][ship_id]
    staged = next((e["t"] for e in ev if e["type"] == "staged"), None)
    cut = next(e["payload"] for e in ev if e["type"] == "cutoff")
    close = next(e["payload"] for e in ev if e["type"] == "window_close")
    appr = next((e["payload"] for e in ev if e["type"] == "approval"), None)
    cutoff = to_min(ship["cutoff"])
    return {"outbound_ready_at": staged, "on_time": staged is not None and to_min(staged) <= cutoff,
            "slack_min": None if staged is None else cutoff - to_min(staged),
            "short_qty": close["qty"] - close["built"], "unbuilt_at_cutoff": cut["unbuilt_at_cutoff"],
            "readiness_at_cutoff": cut["readiness"],
            "approval_deadlines": appr["approval_deadlines"] if appr else None,
            "binding_component": appr["binding_component"] if appr else None}


# --------------------------------------------------------------------------- read models

def _line_view(ents, events, as_of, lid=LINE_A):
    line = ents[lid]
    status, produced, base, wip = "scheduled", 0, None, 0
    for e in events:
        if e["subject"] != lid:
            continue
        p = e["payload"]
        if e["type"] in ("line_started", "line_resumed"):
            status, base = "running", (to_min(e["t"]), p["produced"], p["progress"])
        elif e["type"] in ("line_stopped", "line_down", "line_up", "line_completed"):
            status = {"line_stopped": "stopped", "line_down": "down", "line_up": "stopped",
                      "line_completed": "complete"}[e["type"]]
            produced, wip, base = p["produced"], p["wip"], None
    if status == "running":
        t0, p0, prog0 = base
        produced = min(line["plan_qty"], p0 + (prog0 + line["rate_per_h"] * (as_of - t0)) // 60)
        wip = 1
    return {"status": status, "produced": produced}, produced + wip


def _load_view(ld, mine):
    v = {"status": "planned", "qty": ld["qty"], "loaded_qty": 0, "usable_qty": 0, "eta": None}
    if ld["kind"] == "outbound_load":
        v = {"status": "open", "qty": ld["qty"], "cutoff": ld["cutoff"], "trailer": ld["trailer"]}
        for e in mine:
            if e["type"] == "staging_started":
                v["status"] = "staging"
            elif e["type"] == "staged":
                v.update(status="staged", staged_at=e["t"])
            elif e["type"] == "cutoff" and not e["payload"]["staged"]:
                v.update(status="cutoff_missed", short_at_cutoff=e["payload"]["short_at_cutoff"])
        return v
    held = False
    for e in mine:
        p = e["payload"]
        if e["type"] == "booked":
            v["status"] = "booked"
        elif e["type"] == "loaded":
            v.update(status="loaded", loaded_qty=p["loaded_qty"])
        elif e["type"] == "pickup":
            v.update(status="in_transit", eta=p["eta"])
        elif e["type"] == "eta_update":
            v.update(eta=p["new_eta"], delayed_min=v.get("delayed_min", 0) + p["delay_min"])
        elif e["type"] == "tier1_lot_confirmation":
            held = True
        elif e["type"] in ("arrived", "received", "released"):
            v["status"] = e["type"]
        elif e["type"] == "ready":
            v.update(status="ready", usable_qty=p["usable_qty"])
    if held:
        v.update(status="held", held_qty=ld["qty"], usable_qty=0)
    return v


def snapshot(result: dict, as_of: str) -> dict:
    """Point-in-time view built only from entities and events with t <= as_of."""
    cut = to_min(as_of)
    if not to_min(result["start"]) <= cut <= to_min(result["end"]):
        raise ValueError(f"as_of must be within the demo window {result['start']}-{result['end']}, got {as_of}")
    if result.get("world") == VP_WORLD:
        return _vp_snapshot(result, as_of)
    ents = result["entities"]
    events = [e for e in result["events"] if to_min(e["t"]) <= cut]
    seen = {e["id"] for e in events}
    lines, consumed = {}, {}
    for lid in sorted(_ids(ents, "line")):
        lines[lid], consumed[ents[lid]["consumes"]] = _line_view(ents, events, cut, lid)
    impact = next((e["payload"] for e in reversed(events) if e["type"] == "impact_derived"), None)

    loads = {}
    for lid, ld in ents.items():
        if ld["kind"] not in ("inbound_load", "outbound_load"):
            continue
        if ld.get("added_by") and ld["added_by"] not in seen:
            continue  # not booked yet: invisible
        loads[lid] = _load_view(ld, [e for e in events if e["subject"] == lid])

    sites = {}
    for sid, s in ents.items():
        if s["kind"] != "site":
            continue
        out = sum(e["payload"]["loaded_qty"] for e in events
                  if e["type"] == "loaded" and e["payload"].get("from") == sid)
        inbound = sum(ents[e["subject"]]["qty"] for e in events
                      if e["type"] == "received" and ents[e["subject"]].get("to") == sid
                      and ents[e["subject"]].get("part") == s["part"])
        on_hand = s["on_hand"] - out + inbound
        if s["role"] == "local":  # only lines here that draw this site's part (Line B never draws blowers)
            on_hand -= sum(n for kid, n in consumed.items()
                           if ents[kid]["site"] == sid and ents[kid]["part"] == s["part"])
        sites[sid] = {"on_hand": on_hand, "reserve": s["reserve"], "spare": max(0, on_hand - s["reserve"]),
                      "commitments": {c: ("kept" if on_hand >= ents[c]["qty"] else "at_risk")
                                      for c in _ids(ents, "site_commitment", site=sid)}}

    stock = {}
    for kid in _ids(ents, "stock"):
        ready = sum(e["payload"]["usable_qty"] for e in events if e["type"] == "ready" and e["payload"]["stock"] == kid)
        used = consumed.get(kid, 0)
        stock[kid] = {"released": ents[kid]["released"], "ready_in": ready, "consumed": used,
                      "usable": ents[kid]["released"] + ready - used}
    return {"as_of": as_of, "event_ids": [e["id"] for e in events], "line_a": lines[LINE_A], "lines": lines,
            "impact": impact, "loads": loads, "sites": sites, "stock": stock}


def _vp_snapshot(result: dict, as_of: str) -> dict:
    """Virtual-plant S1 point-in-time view: entities and events with t <= as_of only."""
    cut = to_min(as_of)
    events = [e for e in result["events"] if to_min(e["t"]) <= cut]
    seen = {e["id"] for e in events}
    ents = {k: v for k, v in result["entities"].items() if not v.get("added_by") or v["added_by"] in seen}
    ship_id = next(i for i, e in ents.items() if e["kind"] == "outbound_load")
    ship = ents[ship_id]
    built = sum(1 for s in ship["slots"] if s["serial"] is not None)
    cells = {}
    for cid in sorted(i for i, e in ents.items() if e["kind"] == "cell"):
        view, run = {"status": "idle", "sku": None}, None
        for e in events:
            if e["subject"] != cid:
                continue
            p = e["payload"]
            if e["type"] == "line_down":
                view, run = {"status": "down", "sku": None}, None
            elif e["type"] == "changeover_started":
                view = {"status": "changeover", "sku": None, "to": p["to"]}
            elif e["type"] == "changeover_done":
                view = {"status": "idle", "sku": None}
            elif e["type"] == "line_started":
                view, run = {"status": "running", "sku": p["sku"]}, (to_min(e["t"]), p)
            elif e["type"] == "line_completed":
                view, run = {"status": "idle", "sku": None}, None
                built += p["qty"]
        if run is not None:
            built += min(run[1]["qty"], (cut - run[0]) * 60 // run[1]["cycle_s"])
        cells[cid] = view
    sv = {"status": "open", "qty": ship["qty"], "built": built, "unbuilt": ship["qty"] - built,
          "cutoff": ship["cutoff"]}
    for e in events:
        if e["subject"] != ship_id:
            continue
        if e["type"] == "staging_started":
            sv["status"] = "staging"
        elif e["type"] == "staged":
            sv.update(status="staged", staged_at=e["t"])
        elif e["type"] == "cutoff":
            sv["readiness_at_cutoff"] = e["payload"]["readiness"]
            if sv["status"] == "open":
                sv["status"] = "cutoff_missed"
    last = lambda t: next((e["payload"] for e in reversed(events) if e["type"] == t), None)  # noqa: E731
    return {"as_of": as_of, "event_ids": [e["id"] for e in events], "entities": ents, "cells": cells,
            "shipment": sv, "impact": last("impact_derived"), "approval": last("approval")}


def _outcome(result: dict, lid: str = LINE_A) -> dict:
    """Line ``lid``'s outcome, derived from events only (the end-of-window snapshot plus the timeline)."""
    ents, events = result["entities"], result["events"]
    end = to_min(result["end"])
    oid = _outbound_of(ents, lid)
    stop, since = 0, None
    for e in events:
        if e["subject"] != lid:
            continue
        if e["type"] in ("line_stopped", "line_down") and since is None:
            since = to_min(e["t"])
        elif e["type"] in ("line_started", "line_resumed") and since is not None:
            stop += to_min(e["t"]) - since
            since = None
    if since is not None:
        stop += end - since
    completed = next((e["t"] for e in events if e["type"] == "line_completed" and e["subject"] == lid), None)
    staged = next((e["t"] for e in events if e["type"] == "staged" and e["subject"] == oid), None)
    produced = snapshot(result, result["end"])["lines"][lid]["produced"]
    appr = next((e for e in events if e["type"] == "approval" and e["payload"].get("line") == lid), None)
    return {"line_stop_min": stop, "line_completed_at": completed, "outbound_ready_at": staged,
            "on_time": staged is not None and to_min(staged) <= to_min(ents[oid]["cutoff"]),
            "short_qty": ents[lid]["plan_qty"] - produced,
            "approval_deadlines": appr["payload"]["approval_deadlines"] if appr else None}


# --------------------------------------------------------------------------- CLI (read-only)

def _summary(r: dict) -> dict:
    key = ("tier2_hold_notice", "tier1_lot_confirmation", "eta_update", "line_down", "line_up", "impact_derived",
           "approval", "ready", "line_stopped", "line_resumed", "line_completed", "staged", "cutoff")
    appr = next((e for e in r["events"] if e["type"] == "approval"), None)
    return {"path": r["path"], "outcome": r["outcome"], "line_outcomes": r["line_outcomes"],
            "approval": appr and {"t": appr["t"], "option": appr["payload"]["option"], "line": appr["payload"]["line"],
                                  **({"resume_at": appr["payload"]["resume_at"]} if "resume_at" in appr["payload"]
                                     else {"usable_at": appr["payload"]["usable_at"]}),
                                  "scripted": True, "simulation_only": True},
            "cutoffs": {e["subject"]: {"t": e["t"], **{k: e["payload"][k] for k in
                                                       ("staged", "produced", "qty", "short_at_cutoff")}}
                        for e in r["events"] if e["type"] == "cutoff"},
            "timeline": [{"t": e["t"], "type": e["type"], "subject": e["subject"]}
                         for e in r["events"] if e["type"] in key]}


def _vp_summary(r: dict) -> dict:
    key = ("line_down", "setup_delay", "impact_derived", "approval", "kits_ready", "line_started",
           "line_completed", "staging_started", "staged", "cutoff")
    appr = next((e for e in r["events"] if e["type"] == "approval"), None)
    return {"path": r["path"], "world": r["world"], "outcome": r["outcome"],
            "approval": appr and {"t": appr["t"], "option": appr["payload"]["option"],
                                  "projected_ready_at": appr["payload"]["projected"]["ready_at"],
                                  "scripted": True, "simulation_only": True},
            "cutoffs": {e["subject"]: {"t": e["t"], **{k: e["payload"][k] for k in
                                                       ("staged", "built", "qty", "unbuilt_at_cutoff",
                                                        "short_at_cutoff", "readiness")}}
                        for e in r["events"] if e["type"] == "cutoff"},
            "timeline": [{"t": e["t"], "type": e["type"], "subject": e["subject"]}
                         for e in r["events"] if e["type"] in key]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="python3 -m plant.shared_world",
        description="Synthetic shared-world replay (one 08:00-17:00 demo window, one clock); prints JSON. Read-only: "
                    "no writes, no network. Invalid input exits with status 2.")
    ap.add_argument("path", choices=ALL_PATHS + VP_PATHS + ("all",),
                    help="one path, or 'all' (the shared-world paths; s1_* replay the virtual-plant S1)")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--as-of", metavar="HH:MM", help="print the point-in-time snapshot at this time")
    g.add_argument("--summary", action="store_true", help="print outcome and key timeline only")
    args = ap.parse_args(argv)
    try:
        out = []
        for p in (ALL_PATHS if args.path == "all" else (args.path,)):
            r = replay(p)
            if args.as_of:
                out.append({"path": p, **snapshot(r, args.as_of)})
            elif args.summary:
                out.append(_vp_summary(r) if r["world"] == VP_WORLD else _summary(r))
            else:
                out.append(r)
    except (ValueError, TypeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    json.dump(out[0] if len(out) == 1 else out, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

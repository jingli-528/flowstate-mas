"""Tier 2 supplier-hold replay: deterministic, synthetic simulation (scenario T2_supplier_hold).

Scope (Jing, Discord): plan + simulation only. Stdlib only; no external API, graph,
agents, LLM, broker, deployment or operational writes. Independent of Line A and
of plant/virtual-plant.json, which is never read.

Inputs: plant/tier2-supplier-hold.json holds only declared inputs (site records,
lead times, pickup windows, a synthetic rate card and the two inbound messages).
Everything else is derived here: the shortage, the donor spare, every logistics
timestamp, the approval deadline, met/short per commitment and the cost.

Story
-----
1. A Tier 2 sub-supplier puts a component lot on hold. The notice names only its
   own lot: on its own it says nothing about the local plant.
2. The Tier 1 supplier confirms which inbound lot / ASN contains the held lot.
3. Only once that confirmation is ingested does FlowState derive the impact, citing
   both messages (linked evidence: confirmation.tier2_lot == notice.lot and
   confirmation.inbound_lot/asn == the local inbound record).
4. A scripted approval (simulation only, never a write) picks one option; parts
   then move pickup -> arrived -> received -> quality_released -> kitted. Parts
   count toward the need-by only when kitted by then (quality-released and kitted,
   not merely received).

Pickup windows are finite. Pickup happens at max(approval + pickup lead, window
opens); if that is after the window closes the carrier is missed: a
``pickup_missed`` event is recorded, nothing moves and nothing is charged. No
service outside a declared window is ever assumed.
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path

FIXTURE_PATH = Path(__file__).resolve().parent / "tier2-supplier-hold.json"
SCENARIO = "T2_supplier_hold"
OPTIONS = ("full_transfer", "spare_transfer", "express_replacement", "wait")
MODE = {"full_transfer": "transfer", "spare_transfer": "transfer",
        "express_replacement": "express", "wait": None}
LOGISTICS = ("pickup", "arrived", "received", "quality_released", "kitted")

# Tie-break within the same timestamp: causal order.
_RANK = {"tier2_hold_notice": 0, "tier1_lot_confirmation": 1, "impact_derived": 2, "approval": 3,
         "pickup": 4, "pickup_missed": 4, "arrived": 5, "received": 6, "quality_released": 7,
         "kitted": 8, "need_by": 9}

# Exactly ASCII HH:MM or HH:MM:SS. [0-9] (not \d, which matches non-ASCII digits that
# int() would accept) and fullmatch (``$`` would also match before a trailing newline).
_TIME_RE = re.compile(r"([0-9]{2}):([0-9]{2})(?::([0-9]{2}))?")


# --------------------------------------------------------------------------- time

def to_sec(t: str) -> int:
    m = _TIME_RE.fullmatch(t) if isinstance(t, str) else None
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


# --------------------------------------------------------------------------- fixture / state

def _load_fixture() -> dict:
    """Fresh parse on every call, so no caller can mutate a shared copy."""
    fx = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    if fx.get("scenario") != SCENARIO or fx.get("synthetic") is not True:
        raise ValueError("fixture is not the synthetic T2_supplier_hold scenario")
    return fx


def _initial_state(fx: dict) -> dict:
    loc, don = fx["local"], fx["donor"]
    return {
        "clock": fx["start"],
        "incidents": [],
        "writes": [],
        "local": {"site": loc["site"], "part": loc["part"], "demand": loc["demand"],
                  "released": loc["released"], "inbound": dict(loc["inbound"]),
                  "need_by": loc["need_by"], "shipment": loc["shipment"], "cutoff": loc["cutoff"]},
        "donor": {"site": don["site"], "part": don["part"], "released": don["released"],
                  "commitment": don["commitment"],
                  "commitment_shipment": don["commitment_shipment"]},
        "lead_times": copy.deepcopy(fx["lead_times"]),
        "pickup_windows": copy.deepcopy(fx["pickup_windows"]),
    }


def initial_state() -> dict:
    """Healthy 09:00 state before any notice; a fresh copy on every call."""
    return _initial_state(_load_fixture())


# --------------------------------------------------------------------------- derivations

def derive_impact(state: dict, notice: dict, confirmation: dict):
    """Link Tier 2 notice -> Tier 1 confirmation -> local inbound record.

    Pure. Returns None unless the evidence chains: the confirmation names the
    notice's held lot, and its inbound lot/ASN match the local inbound record.
    """
    n, c = notice["payload"], confirmation["payload"]
    inbound = state["local"]["inbound"]
    if c.get("tier2_lot") != n.get("lot"):
        return None
    if (c.get("inbound_lot"), c.get("asn")) != (inbound["lot"], inbound["asn"]):
        return None
    loc = state["local"]
    held = min(int(c["qty"]), inbound["qty"])
    unaffected = inbound["qty"] - held
    credited = unaffected_credited(state, unaffected)
    shortage = max(0, loc["demand"] - loc["released"] - credited)
    derivation = (f"demand {loc['demand']} - released {loc['released']} "
                  f"- unaffected inbound {credited} = {shortage}")
    if unaffected > credited:
        derivation += (f" ({unaffected} unaffected inbound not counted: no evidence it is usable "
                       f"by need_by {loc['need_by']})")
    return {
        "tier2_lot": n["lot"], "inbound_lot": inbound["lot"], "asn": inbound["asn"],
        "held_qty": held, "demand": loc["demand"], "released": loc["released"],
        "unaffected_inbound": unaffected, "unaffected_credited": credited, "shortage": shortage,
        "need_by": loc["need_by"], "shipment": loc["shipment"],
        "derivation": derivation,
    }


def unaffected_credited(state: dict, unaffected: int) -> int:
    """Unaffected inbound quantity that may count toward the need-by checkpoint.

    Credited only on fixture evidence: the inbound record declares ``available_at``
    (time those parts are kitted and usable) no later than need_by. Without that
    evidence nothing is credited. The same number is used for the shortage and for
    available-at-need-by, so the two always agree.
    """
    inbound, need_by = state["local"]["inbound"], to_sec(state["local"]["need_by"])
    at = inbound.get("available_at")
    if unaffected <= 0 or at is None or to_sec(at) > need_by:
        return 0
    return unaffected


def _chain_after_pickup_s(lt: dict, mode: str) -> int:
    return (lt[mode]["transit_min"] + lt["receiving_min"] + lt["quality_min"] + lt["kitting_min"]) * 60


def approval_deadline(state: dict, mode: str | None):
    """Latest approval that still gets parts kitted by need_by inside the pickup window."""
    if mode is None:
        return None
    lt, win = state["lead_times"], state["pickup_windows"][mode]
    pa = lt[mode]["pickup_after_approval_min"] * 60
    latest_pickup = min(to_sec(state["local"]["need_by"]) - _chain_after_pickup_s(lt, mode),
                        to_sec(win["closes"]))
    if latest_pickup < to_sec(win["opens"]):
        return None  # no approval time can work
    return latest_pickup - pa


def _option_qty(option: str, shortage: int, donor: dict) -> int:
    spare = max(0, donor["released"] - donor["commitment"])
    if option == "full_transfer":
        return min(shortage, donor["released"])
    if option == "spare_transfer":
        return min(shortage, spare)
    if option == "express_replacement":
        return shortage
    return 0


# --------------------------------------------------------------------------- replay

def _validate(option, approve_at, impact_at: int, default: str, cutoff: str):
    """Approval rules: wait takes none; any other option is approved between the
    moment the impact is known and the shipment cutoff, both inclusive. An approval
    after the approval deadline but by the cutoff is allowed and simply misses."""
    if option not in OPTIONS:
        raise ValueError(f"option must be one of {OPTIONS}, got {option!r}")
    if option == "wait":
        if approve_at is not None:
            raise ValueError("wait takes no approval (nothing to approve); omit --approve-at")
        return None
    s = to_sec(default if approve_at is None else approve_at)
    if s < impact_at:
        raise ValueError(f"approve_at {approve_at} is before the impact is known ({fmt(impact_at)})")
    if s > to_sec(cutoff):
        raise ValueError(f"approve_at {approve_at} is after the {cutoff} shipment cutoff")
    return s


def replay(option: str, *, approve_at: str | None = None) -> dict:
    fx = _load_fixture()
    state = _initial_state(fx)
    initial = copy.deepcopy(state)
    script = fx["script"]
    lt, mode = state["lead_times"], MODE.get(option)
    loc, don = state["local"], state["donor"]

    n_in, c_in = script["tier2_hold_notice"], script["tier1_lot_confirmation"]
    raw = []  # (t, rank, key, event-without-seq)

    def add(key, t, type_, source, payload, ingest_t=None):
        raw.append((t, _RANK[type_], key, {"t": t, "ingest_t": t if ingest_t is None else ingest_t,
                                             "type": type_, "source": source, "payload": payload}))

    notice = {"payload": {"supplier": n_in["supplier"], "lot": n_in["lot"],
                          "component": n_in["component"], "status": "ON_HOLD", "reason": n_in["reason"]}}
    conf = {"payload": {"tier2_lot": c_in["tier2_lot"], "inbound_lot": c_in["inbound_lot"],
                        "asn": c_in["asn"], "qty": c_in["qty"]}}
    add("notice", to_sec(n_in["t"]), "tier2_hold_notice", n_in["source"], notice["payload"],
        to_sec(n_in["ingest_t"]))
    add("conf", to_sec(c_in["t"]), "tier1_lot_confirmation", c_in["source"], conf["payload"],
        to_sec(c_in["ingest_t"]))

    # FlowState can only link the evidence once both messages are ingested.
    impact_at = max(to_sec(n_in["ingest_t"]), to_sec(c_in["ingest_t"]))
    approve_s = _validate(option, approve_at, impact_at, script["default_approve_at"], loc["cutoff"])
    impact = derive_impact(state, notice, conf)
    if impact is None:
        raise ValueError("Tier 1 confirmation does not link the held Tier 2 lot to a local inbound lot")
    loc["inbound"]["status"] = "ON_HOLD"
    state["incidents"].append("INC-T2-0001")
    add("impact", impact_at, "impact_derived", "FLOWSTATE",
        {"incident": "INC-T2-0001", **impact, "evidence": ["notice", "conf"]})

    shortage = impact["shortage"]
    qty = _option_qty(option, shortage, don)
    deadline = approval_deadline(state, mode)
    need_by = to_sec(loc["need_by"])

    approval = None
    times = {}
    pickup_info = None
    if mode is not None:
        approval = {"at": fmt(approve_s), "option": option, "scripted": True}
        add("approval", approve_s, "approval", "SCRIPTED_APPROVER",
            {"option": option, "qty": qty, "scripted": True, "simulation_only": True})
        win = state["pickup_windows"][mode]
        opens, closes = to_sec(win["opens"]), to_sec(win["closes"])
        ready_for_pickup = approve_s + lt[mode]["pickup_after_approval_min"] * 60
        pickup = max(ready_for_pickup, opens)
        src = don["site"] if mode == "transfer" else fx["alternate_source"]["site"]
        carrier = "CARRIER-MILKRUN" if mode == "transfer" else "CARRIER-EXPEDITE"
        pickup_info = {"mode": mode, "window_opens": win["opens"], "window_closes": win["closes"],
                       "at": None, "missed": False}
        if pickup > closes:
            pickup_info["missed"] = True
            add("missed", max(closes, approve_s), "pickup_missed", carrier,
                {"qty": qty, "from": src, "to": loc["site"], "mode": mode,
                 "window": dict(win), "earliest_ready": fmt(ready_for_pickup)})
        else:
            pickup_info["at"] = fmt(pickup)
            times["pickup"] = pickup
            times["arrived"] = pickup + lt[mode]["transit_min"] * 60
            times["received"] = times["arrived"] + lt["receiving_min"] * 60
            times["quality_released"] = times["received"] + lt["quality_min"] * 60
            times["kitted"] = times["quality_released"] + lt["kitting_min"] * 60
            base = {"qty": qty, "part": loc["part"]}
            add("pickup", times["pickup"], "pickup", carrier,
                {**base, "from": src, "to": loc["site"], "mode": mode})
            add("arrived", times["arrived"], "arrived", carrier, {**base, "at": loc["site"]})
            add("received", times["received"], "received", "WMS", dict(base))
            add("quality_released", times["quality_released"], "quality_released", "QMS", dict(base))
            add("kitted", times["kitted"], "kitted", "MES", {**base, "shipment": loc["shipment"]})

    moved = bool(times)
    kitted = times.get("kitted")
    usable = qty if kitted is not None and kitted <= need_by else 0
    # Same unaffected credit as the shortage (see unaffected_credited), so they agree.
    credited = impact["unaffected_credited"]
    available = loc["released"] + credited + usable
    local_short = max(0, loc["demand"] - available)
    add("need_by", need_by, "need_by", "SIM_CLOCK",
        {"site": loc["site"], "shipment": loc["shipment"], "available": available,
         "demand": loc["demand"]})

    # Sort causally and number; resolve evidence keys to seqs.
    raw.sort(key=lambda r: (r[0], r[1]))
    seq_of, events = {}, []
    for i, (_, _, key, ev) in enumerate(raw, start=1):
        seq_of[key] = i
    for i, (_, _, key, ev) in enumerate(raw, start=1):
        p = copy.deepcopy(ev["payload"])
        if "evidence" in p:
            p["evidence_seqs"] = [seq_of[k] for k in p.pop("evidence")]
        assert ev["ingest_t"] >= ev["t"]
        events.append({"t": fmt(ev["t"]), "seq": i, "ingest_t": fmt(ev["ingest_t"]),
                       "type": ev["type"], "source": ev["source"], "payload": p})

    transferred = qty if moved and mode == "transfer" else 0
    remaining = don["released"] - transferred
    donor_short = max(0, don["commitment"] - remaining)

    if mode is None:
        cost = {"amount": 0, "currency": "USD", "source": None, "note": "nothing moves"}
    else:
        rate = fx["rates"][mode]
        if moved:
            amount = rate["base_usd"] + rate["per_unit_usd"] * qty
            note = f"{rate['base_usd']} + {rate['per_unit_usd']} x {qty}"
        else:
            amount, note = 0, "pickup window missed: service not used, not charged"
        cost = {"amount": amount, "currency": "USD",
                "source": f"synthetic rate card {rate['id']} ({FIXTURE_PATH.name})", "note": note}

    outcome = {
        "need_by": loc["need_by"],
        "approval_deadline": fmt(deadline) if deadline is not None else None,
        "pickup": pickup_info,
        "local": {
            "site": loc["site"], "shipment": loc["shipment"],
            "demand": loc["demand"], "released_before": loc["released"], "shortage": shortage,
            "unaffected_credited": credited,
            # Counts parts received, quality-released AND kitted by need_by (usable), not just received.
            "received_by_need_by": usable, "available_at_need_by": available,
            "met": local_short == 0, "short": local_short,
            "kitted_at": fmt(kitted) if kitted is not None else None,
            "slack_min": (need_by - kitted) // 60 if kitted is not None else None,
        },
        "donor": {
            "site": don["site"], "shipment": don["commitment_shipment"],
            "released": don["released"], "commitment": don["commitment"],
            "spare": max(0, don["released"] - don["commitment"]),
            "transferred": transferred, "remaining": remaining,
            "met": donor_short == 0, "short": donor_short,
        },
        "cost": cost,
    }
    return {
        "scenario": SCENARIO,
        "synthetic": True,
        "option": option,
        "initial_state": initial,
        "events": events,
        "approval": approval,
        "writes": [],
        "outcome": outcome,
    }


def view(result: dict, as_of: str) -> list:
    """Events that happened AND were ingested by as_of (no future leakage)."""
    cut = to_sec(as_of)
    return [copy.deepcopy(e) for e in result["events"]
            if to_sec(e["t"]) <= cut and to_sec(e["ingest_t"]) <= cut]


_HHMM_RE = re.compile(r"[0-9]{2}:[0-9]{2}")  # used with fullmatch: exact ASCII HH:MM
AS_OF_RANGE = ("09:00", "13:00")  # scenario start .. shipment cutoff


def point_in_time(option: str, as_of: str) -> dict:
    """Point-in-time replay review: what FlowState knew at ``as_of`` for one option.

    Pure and stateless. Built only from events visible at as_of (``view``), so
    nothing not yet ingested leaks: before the Tier 1 confirmation the impact,
    lot, ASN, shipments and every result are ``unknown``; stage times appear only
    once their event is visible; met/short and cost only at the need-by checkpoint.

    Commitments and cost are projected from visible events, never copied from the
    completed replay: the local result comes from the need_by event; donor stock is
    subtracted and the move is charged only once its ``pickup`` is visible. If an
    approved move has neither a visible pickup nor a visible ``pickup_missed`` at
    the checkpoint, the donor (for a transfer) and the cost stay ``pending``.
    """
    if option not in OPTIONS:
        raise ValueError(f"option must be one of {OPTIONS}, got {option!r}")
    if not isinstance(as_of, str) or not _HHMM_RE.fullmatch(as_of):
        raise ValueError(f"as_of must be HH:MM, got {as_of!r}")
    lo, hi = (to_sec(t) for t in AS_OF_RANGE)
    if not lo <= to_sec(as_of) <= hi:
        raise ValueError(f"as_of must be between {AS_OF_RANGE[0]} and {AS_OF_RANGE[1]}")
    r = replay(option)
    events = view(r, as_of)
    seen = {e["type"]: e for e in events}
    out = {"scenario": SCENARIO, "synthetic": True, "mode": "point_in_time_replay",
           "option": option, "as_of": as_of, "events": events}
    unknown = {"state": "unknown"}
    if "impact_derived" not in seen:
        out["impact"] = dict(unknown)
        out["stages"] = {"received": dict(unknown), "available": dict(unknown)}
        out["commitments"] = {"local": dict(unknown), "donor": dict(unknown)}
        return out

    imp = seen["impact_derived"]
    p = imp["payload"]
    out["impact"] = {"state": "confirmed", "at": imp["t"], "evidence_seqs": p["evidence_seqs"],
                     **{k: p[k] for k in ("tier2_lot", "inbound_lot", "asn", "held_qty", "shortage",
                                          "need_by", "shipment", "derivation")}}
    o = r["outcome"]
    out["plan"] = {"approval_deadline": o["approval_deadline"],
                   "pickup_window": ({"opens": o["pickup"]["window_opens"], "closes": o["pickup"]["window_closes"]}
                                     if o["pickup"] else None)}

    def stage(type_):
        if MODE[option] is None:
            return {"state": "none"}
        if "pickup_missed" in seen:
            return {"state": "missed"}
        if type_ in seen:
            return {"state": "done", "at": seen[type_]["t"], "qty": seen[type_]["payload"]["qty"]}
        return {"state": "pending"}

    out["stages"] = {"received": stage("received"), "available": stage("kitted")}
    loc, don = o["local"], o["donor"]
    local = {"site": loc["site"], "shipment": loc["shipment"], "demand": loc["demand"], "need_by": o["need_by"]}
    donor = {"site": don["site"], "shipment": don["shipment"], "commitment": don["commitment"]}
    if "need_by" in seen:
        nb = seen["need_by"]["payload"]
        short = max(0, nb["demand"] - nb["available"])
        local.update(state="met" if short == 0 else "short", short=short, available=nb["available"])
        mode = MODE[option]
        # The move's fate is known once nothing moves, the pickup is seen, or the miss is seen.
        settled = mode is None or "pickup" in seen or "pickup_missed" in seen
        if settled or mode != "transfer":
            # Donor stock leaves only with an observed transfer pickup (replay sets
            # transferred > 0 only then), so these numbers are all event-backed.
            donor.update(state="met" if don["met"] else "short", short=don["short"],
                         transferred=don["transferred"], remaining=don["remaining"])
        else:
            donor.update(state="pending", transferred=0, remaining=don["released"],
                         note="approved transfer not yet picked up: no donor stock moved")
        if settled:
            out["outcome"] = {"cost_usd": o["cost"]["amount"], "cost_note": o["cost"]["note"],
                              "cost_source": o["cost"]["source"]}
        else:
            out["outcome"] = {"cost_state": "pending", "cost_usd": None,
                              "cost_note": "pickup not yet observed: not charged",
                              "cost_source": o["cost"]["source"]}
    else:
        local["state"] = donor["state"] = "pending"
    out["commitments"] = {"local": local, "donor": donor}
    return out


# --------------------------------------------------------------------------- CLI

def _summary(r: dict) -> dict:
    o = r["outcome"]
    return {"option": r["option"], "approval": r["approval"],
            "approval_deadline": o["approval_deadline"], "pickup": o["pickup"],
            "local": {k: o["local"][k] for k in ("met", "short", "kitted_at", "slack_min")},
            "donor": {k: o["donor"][k] for k in ("met", "short", "transferred")},
            "cost_usd": o["cost"]["amount"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="python3 -m plant.tier2_replay",
        description="Synthetic Tier 2 supplier-hold replay; prints JSON. Simulation only: no writes, no network. "
                    "Times are exact ASCII HH:MM or HH:MM:SS. Invalid input exits with status 2.")
    ap.add_argument("option", choices=OPTIONS + ("all",),
                    help="one option, or 'all' for the four options in order")
    ap.add_argument("--approve-at", metavar="HH:MM",
                    help="scripted approval time, default 09:30. Must be from 09:15 (impact known) to 13:00 "
                         "(shipment cutoff) inclusive; after the approval deadline the move misses. "
                         "Rejected for 'wait', which has nothing to approve. With 'all' it applies to the "
                         "three moving options and wait runs without an approval.")
    view_or_summary = ap.add_mutually_exclusive_group()
    view_or_summary.add_argument("--as-of", metavar="HH:MM",
                                 help="print only events both occurred and ingested by this time")
    view_or_summary.add_argument("--summary", action="store_true", help="print a compact outcome summary")
    args = ap.parse_args(argv)
    opts = OPTIONS if args.option == "all" else (args.option,)
    try:
        out = []
        for o in opts:
            # Only 'all' drops the approval for wait; an explicit 'wait --approve-at' is an error.
            approve_at = None if (o == "wait" and args.option == "all") else args.approve_at
            r = replay(o, approve_at=approve_at)
            if args.as_of:
                out.append({"option": o, "as_of": args.as_of, "events": view(r, args.as_of)})
            elif args.summary:
                out.append(_summary(r))
            else:
                out.append(r)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    json.dump(out[0] if len(out) == 1 else out, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

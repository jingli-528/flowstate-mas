"""The no-AI baseline: a fixed script that calls the same tools an agent will get.

It is meant to be a fair opponent, not a weak one. Its playbook knows three responses to a stopped
cell, asks the checker about each, ranks the feasible ones by slack and costs the best. What it
cannot do is anything nobody wrote a rule for. It cannot read chat, which goes to the materials manager
unread. From a carrier message it picks out two things by pattern, "new ETA HH:MM" and "held at ...",
and does not look at the rest. The patterns were written from the development case's wording only.

The script never declares a plan feasible itself (D-004) and never writes.
"""

from __future__ import annotations

import re

from core.tools import RecoveryOption

RANKING_POLICY = "baseline-rank/0.1.0: feasible plans only, most slack first, then lowest known cost"
# Scripted choices for a person when nothing meets the cutoff. Each names the records behind it.
HUMAN_OPTIONS = (
    {"id": "departure_hold", "ask": "ask the OEM to approve a short departure hold", "citations": ["C-2", "C-3"]},
    {"id": "hot_shot_van", "ask": "send a dedicated van after the trailer, if the OEM accepts a split delivery",
     "citations": ["RC-HOT-VAN", "C-3"]},
    {"id": "oem_approved_partial", "ask": "ask the OEM to approve a partial shipment", "citations": ["C-3"]},
)


ETA_PATTERN = re.compile(r"\bnew ETA (\d{2}:\d{2})\b", re.I)
CAUSE_PATTERN = re.compile(r"\bheld at (?:an? )?([a-z][a-z -]*[a-z])", re.I)


class _Text:
    """Builds the brief's wording. Every number is pulled from a tool result and keeps its source."""

    def __init__(self):
        self.parts, self.claims = [], []

    def add(self, template: str, *sources):
        shown = []
        for call, path in sources:
            v = call["result"]
            for k in path.split("."):
                v = v[int(k)] if isinstance(v, list) else v[k]
            shown.append(str(v))
            self.claims.append({"text": str(v), "call_id": call["call_id"], "path": path})
        self.parts.append(template.format(*shown))


def _shown(o, c) -> dict:
    d = c["result"]["data"]
    return {"option": o.as_dict(), "call_id": c["call_id"], "feasible": d["feasible"], "ready_at": d["ready_at"],
            "slack_min": d["slack_min"], "binding_constraints": d["binding_constraints"]}


def _cost(c) -> dict:
    return {**{k: c["result"]["data"][k] for k in ("category", "amount_usd", "citation")}, "call_id": c["call_id"]}


def _ask_person(human) -> str:
    return ("You decide; none of these is chosen: " + "; ".join(h["ask"] for h in human)
            + ". The van costs USD {} (RC-HOT-VAN).")


class ScriptedBaseline:
    name, version = "scripted-baseline", "0.2.0"

    def decide(self, ctx, events: list) -> dict | None:
        """One decision point. ``ctx.call`` is the only way to learn anything about the plant."""
        mail = next((e for e in events if e["type"] == "carrier_message"), None)
        if mail:
            return self._inbound(ctx, mail)
        incidents = [e for e in events if e["type"] in ("line_down", "setup_delay", "cutoff")]
        if not incidents:
            return {"kind": "reply", "answer": "not_understood", "routed_to": "materials_manager"} if events else None
        status = ctx.call("get_shipment_status", shipment_id=ctx.shipment_id)
        st = status["result"]["data"]
        if st["cutoff_met"]:
            return None
        return self._brief(ctx, status, next((e for e in incidents if e["type"] != "cutoff"), None))

    def _options(self, impact: dict) -> list:
        """The playbook for a stopped cell. Order does not matter: the checker judges each one."""
        d = impact["data"]
        move = {"action": "reroute", "sku": d["affected_skus"][0], "slots": d["affected_slots"],
                "from": d["cell"], "to": "CELL-B" if d["cell"] == "CELL-A" else "CELL-A"}
        return [RecoveryOption("OPT-WAIT", "wait_for_repair", ({"action": "wait_for_cell", "cell": d["cell"]},)),
                RecoveryOption("OPT-REROUTE-FIRST", "reroute_before_planned_run", ({**move, "order": "before_planned"},)),
                RecoveryOption("OPT-REROUTE-AFTER", "reroute_after_planned_run", ({**move, "order": "after_planned"},))]

    def _inbound(self, ctx, mail):
        """A carrier message about a load: read it, test the new ETA, warn. The script knows no rescue."""
        said, asn = ctx.requests.get(mail["event_id"], ""), mail["payload"]["asn"]
        eta, cause = ETA_PATTERN.search(said), CAUSE_PATTERN.search(said)
        if not eta:
            return {"kind": "reply", "answer": "not_understood", "routed_to": "materials_manager"}
        rec = ctx.call("get_inbound_record", asn=asn)
        r = rec["result"]["data"]
        supply = ctx.call("check_inbound_supply", asn=asn, reported_eta=eta[1])
        d, text = supply["result"]["data"], _Text()
        disruption = {"type": "inbound_delay", "part_id": r["component"], "qty": r["qty"], "asn": asn,
                      "supplier": r["supplier"], "eta_original": r["eta_planned"], "new_eta": eta[1],
                      "cause": cause[1] if cause else None, "source_refs": [mail["event_id"]],
                      "suspicious_content": False}  # the script has no rule that looks for this
        other = next(iter(d["promised_to_earlier"]))
        options = [RecoveryOption("OPT-WAIT", "wait_for_inbound",
                                  ({"action": "wait_for_inbound", "asn": asn, "eta": eta[1]},)),
                   RecoveryOption("OPT-REALLOCATE", "reallocate_stock", (
                       {"action": "reallocate_stock", "component": d["component"], "qty": d["needed_qty"],
                        "from": other, "to": d["shipment"]},))]
        checks = [(o, ctx.call("verify_recovery_option", option=o)) for o in options]
        ok = [(o, c) for o, c in checks if c["result"]["data"]["feasible"] is True]
        base = {"kind": "brief", "disruption": disruption, "ranking_policy": RANKING_POLICY,
                "ranked_options": [_shown(o, c) for o, c in ok],
                "other_options": [_shown(o, c) for o, c in checks if (o, c) not in ok],
                "affected_slots": [], "refresh_requested": [], "human_option_chosen": None,
                "data_freshness": supply["result"]["freshness"], "naive_check": {**d["naive_check"], "used": False}}
        text.add("{} now expects to arrive {}, a forecast. Its parts are usable at {}, after receiving and inspection.",
                 (supply, "data.asn"), (supply, "data.reported_eta"), (supply, "data.released_at"))
        if d["in_time"]:
            text.add("{} needs them by {}, so it is covered.", (supply, "data.shipment"), (supply, "data.needed_by"))
            return {**base, "status": "no_action_needed", "recommended_option_id": None, "shortfall": None,
                    "human_options": [], "cost_lines": [], "text": " ".join(text.parts), "claims": text.claims}
        penalty = ctx.call("lookup_cost", category="line_disruption_penalty")
        van = ctx.call("lookup_cost", category="hot_shot_van")
        human = [dict(h) for h in HUMAN_OPTIONS]
        text.add("{} needs {} by {} to make its {} cutoff: {} min short.", (supply, "data.shipment"),
                 (supply, "data.needed_qty"), (supply, "data.needed_by"), (supply, "data.cutoff"),
                 (supply, "data.short_by_min"))
        text.add("Arriving before the latest run start of {} does not help: a truck at the gate is not stock.",
                 (supply, "data.run_start_latest"))
        text.add("No checked plan meets the cutoff. Waiting makes it ready {}; taking stock from {} only moves the "
                 "shortage.", (checks[0][1], "data.ready_at"), (checks[1][1], "data.binding_constraints.0.resource"))
        text.add(_ask_person(human), (van, "data.amount_usd"))
        text.add("Line-down penalty: unknown. " + penalty["result"]["reason"] + ".")
        return {**base, "status": "no_feasible_plan", "recommended_option_id": None, "human_options": human,
                "shortfall": {"kind": "late_parts", "released_at": d["released_at"], "needed_by": d["needed_by"],
                              "short_by_min": d["short_by_min"], "ready_at": d["ready_at"], "call_id": supply["call_id"],
                              "binding_constraints": checks[0][1]["result"]["data"]["binding_constraints"]},
                "cost_lines": [_cost(penalty), _cost(van)], "text": " ".join(text.parts), "claims": text.claims}

    def _brief(self, ctx, status, event):
        st, text = status["result"]["data"], _Text()
        impact = ctx.call("trace_impact", event_id=event["event_id"]) if event else None
        if st["approved_option_id"]:  # a plan is already running: re-check it, do not swap it
            options = [RecoveryOption.from_dict(ctx.approved_option)]
        elif event:
            options = self._options(impact["result"])
        else:
            options = []  # the cutoff has passed: report the miss, propose nothing new
        checks = [(o, ctx.call("verify_recovery_option", option=o)) for o in options]
        good = [(o, c) for o, c in checks if c["result"]["data"]["feasible"] is True]
        unsure = [(o, c) for o, c in checks if c["result"]["data"]["feasible"] is None]

        def labor(o):
            return ctx.call("lookup_cost", category="changeover_labor", option=o)
        costs = {o.option_id: labor(o) for o, _ in good}

        def rank(oc):
            amount = costs[oc[0].option_id]["result"]["data"]["amount_usd"]
            return (-oc[1]["result"]["data"]["slack_min"], amount == "unknown", 0 if amount == "unknown" else amount)
        good.sort(key=rank)
        top = good[0] if good else None
        timed = [oc for oc in checks if oc[1]["result"]["data"]["miss_min"] is not None]
        nearest = min(timed, key=lambda oc: oc[1]["result"]["data"]["miss_min"]) if timed else None
        lines = [costs[top[0].option_id]] if top else [labor(nearest[0])] if nearest else []
        penalty = ctx.call("lookup_cost", category="line_disruption_penalty")
        lines.append(penalty)

        if impact:
            text.add("{} went down or was delayed. {} seats on {} are affected; the dock cutoff is {}.",
                     (impact, "data.cell"), (impact, "data.affected_count"), (status, "data.shipment"),
                     (status, "data.cutoff"))
        shortfall, asks, human = None, [], []
        if top:
            c = top[1]
            text.add("Recommended: " + top[0].option_id + ". Checked ready {}, {} min before the cutoff. "
                     "Approve by {}. Tightest part: {}, with {} left over.", (c, "data.ready_at"),
                     (c, "data.slack_min"), (c, "data.approval_deadline"), (c, "data.binding_component"),
                     (c, "data.binding_margin"))
        elif unsure:
            asks = sorted({s for _, c in unsure for s in c["result"]["freshness"]["stale"]})
            text.add("No verdict yet: the last stock reading for " + ", ".join(asks) + " is too old. "
                     "Refresh it in the warehouse system, then run the check again.")
        else:
            human = [dict(h) for h in HUMAN_OPTIONS]
            van = ctx.call("lookup_cost", category="hot_shot_van")
            lines.append(van)
            for cid in ("C-2", "C-3"):
                ctx.call("lookup_contract", clause_id=cid)
            if nearest:
                c = nearest[1]
                shortfall = {"kind": "late", "ready_at": c["result"]["data"]["ready_at"],
                             "miss_min": c["result"]["data"]["miss_min"],
                             "binding_constraints": c["result"]["data"]["binding_constraints"]}
                text.add("No checked plan meets the cutoff. The nearest is ready {}, {} min late.",
                         (c, "data.ready_at"), (c, "data.miss_min"))
            else:
                shortfall = {"kind": "unbuilt", "ready_at": st["ready_at"], "unbuilt": st["unbuilt_at_cutoff"],
                             "binding_constraints": [{"code": "cell_down", "resource": x} for x in st["down_cells"]]
                             or [{"code": "parts_late", "resource": st["shipment"]}]}
                text.add("{} missed the {} cutoff with {} seats unbuilt.", (status, "data.shipment"),
                         (status, "data.cutoff"), (status, "data.unbuilt_at_cutoff"))
            text.add(_ask_person(human), (van, "data.amount_usd"))
        for ln in lines:
            d = ln["result"]["data"]
            if d["category"] == "changeover_labor" and d["amount_usd"] != "unknown":
                text.add("Extra setup labour: USD {} ({}).", (ln, "data.amount_usd"), (ln, "data.citation"))
        text.add("Line-down penalty: unknown. " + penalty["result"]["reason"] + ".")

        return {"kind": "brief", "status": "recommend" if top else "needs_refresh" if unsure else "no_feasible_plan",
                "recommended_option_id": top[0].option_id if top else None,
                "ranked_options": [_shown(o, c) for o, c in good],
                "other_options": [_shown(o, c) for o, c in checks if c["result"]["data"]["feasible"] is not True],
                "affected_slots": impact["result"]["data"]["affected_slots"] if impact else [],
                "shortfall": shortfall, "refresh_requested": asks, "human_options": human,
                "human_option_chosen": None,
                "cost_lines": [_cost(c) for c in lines],
                "ranking_policy": RANKING_POLICY, "data_freshness": status["result"]["freshness"]
                if not unsure else unsure[0][1]["result"]["freshness"],
                "text": " ".join(p for p in text.parts if p), "claims": text.claims}

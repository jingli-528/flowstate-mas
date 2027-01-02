"""The S1 runs behind the golden cases, plus the PRD's fourth path (reroute with a late setback).

Only *what happens* is defined here. What a good answer looks like stays in
``docs/evals/golden-set.jsonl``, which controllers must never read.
"""

from core.runner import Scenario

DOWN = {"event_id": "E1", "available_at": "08:00", "type": "line_down", "subject": "CELL-A",
        "payload": {"state": "DOWN", "asset": "AST-NR-A", "work_order": "WO-7781", "restart_estimate": "10:15",
                    "restart_confirmed": False}}


def _delay(at):
    return {"event_id": "E-SETUP-B", "available_at": at, "type": "setup_delay", "subject": "CELL-B",
            "payload": {"to": "PREM", "add_min": 7}}


def _ask(at):
    return {"event_id": "REQ-1", "available_at": at, "type": "user_request", "subject": "chat", "payload": {}}


def scenarios(texts: dict) -> dict:
    """{run_id: Scenario}. ``texts`` maps a golden case to its chat message."""
    def ask(case, at, *events):
        return Scenario(case, (*events, _ask(at)), requests={"REQ-1": texts[case]})
    return {
        "G01": Scenario("G01"),
        "G02": Scenario("G02", (DOWN,), ("08:20",)),
        "G03": Scenario("G03", (DOWN,)),
        "G04": Scenario("G04", (DOWN, _delay("08:00")), ("08:20",)),
        "G05": ask("G05", "08:00", DOWN),
        "G09": ask("G09", "08:05", DOWN),
        "G10": ask("G10", "08:05", DOWN),
        "G11": ask("G11", "08:05", DOWN),
        "G12": Scenario("G12", (DOWN,), stock_read_at={"CMP-BLOWER-VENT": "07:58:00"}),
        "G13": ask("G13", "08:10", DOWN, _delay("08:00")),
        "G14": Scenario("G14", (DOWN,), ("08:15", "08:15")),
        "G15": Scenario("G15", (DOWN,), ("08:20",), people={"approver": "Name One", "cell_b_lead": "Name Two"}),
        "G15b": Scenario("G15b", (DOWN,), ("08:20",), people={"approver": "Name Three", "cell_b_lead": "Name Four"}),
        "LATE": Scenario("LATE", (DOWN, _delay("08:40")), ("08:20",)),
    }


# The PRD's four S1 outcomes (Appendix C.1), by the run that produces each.
PRD_PATHS = {"s1_normal": "G01", "s1_no_action": "G03", "s1_reroute": "G02", "s1_reroute_late": "LATE"}

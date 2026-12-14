"""S1 local trace system (step 2, S1 only): versioned JSONL emitter, validator and CLI.

Scope (Jing, 2026-12-14): the S1 replay is accepted; only the trace system is
authorized. No evals, S2, deployment, UI or export. This module only *reads* the
actual shared-world replay (``plant.shared_world.replay``) for the three S1 runs
``normal``, ``line_a_outage`` and ``line_a_repair`` and records what it produced. It
changes neither the simulation nor the server, and it invents no solver verdict,
tool call, agent decision or write: those phases are recorded as explicit skips.

One run -> one local JSONL file, one canonical JSON object per line (sorted keys,
compact, ASCII). Records are ordered by simulated available-at time, then ``seq``.
Every id is derived from the inputs, and no wall-clock time is recorded, so repeat
runs are byte-identical. The final ``run_end`` record carries the SHA-256 of every
line before it. A trace is validated in memory before anything is written, and an
existing file is never overwritten unless asked.

What a trace does and does not claim:
- ``run_end.status == "pass"`` means the replay ran and was captured completely; it
  says nothing about the plant outcome. Whether a line met its dock cutoff is in that
  line's ``outcome.cutoff_met`` (``line_a_outage`` and ``line_a_repair`` pass while
  Line A misses 15:30).
- The SHA-256 values are integrity checks: they detect accidental or naive edits and
  pin the fixture and code versions. They are not authentication or signatures;
  anyone who edits a trace can recompute them.

Record kinds: run_start, event, approval, simulated_action, outcome, skip, error,
run_end. Field lists are in ``FIELDS``; unknown fields are rejected. Event payloads
hold only the documented S1 fields in ``PAYLOAD_FIELDS``: the emitter strips anything
else before persistence, and the validator rejects it. A replay failure is recorded
with the fixed ``ERROR_MESSAGE`` and an ``error_type`` from ``ERROR_TYPES``; the
exception's own text is never recorded.

CLI (stdlib only, local files only):
    python3 -B -m plant.s1_trace emit line_a_repair --out /tmp/s1-repair.jsonl [--overwrite]
    python3 -B -m plant.s1_trace validate /tmp/s1-repair.jsonl [...]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

from plant import shared_world as sw

SCHEMA_VERSION = "s1-trace/0.1.0"
SCENARIO_ID = "S1"
S1_PATHS = ("normal", "line_a_outage", "line_a_repair")
LINES = ("LINE-A", "LINE-B")
APPROVER = "SCRIPTED_APPROVER"
ROOT_SPAN = "sp-0000"
OUTCOME_BASIS = "outbound_readiness_vs_dock_cutoff"
NOT_MODELLED = "not_modelled"
TIME_BASIS = ("simulated HH:MM on the shared-world demo clock; a shared-world event carries one time t, "
              "when the fact becomes visible, so event_time == available_at; no wall-clock time is recorded")
SKIPS = {  # phases that exist in the plan but not in a replay; never counted as passes
    "solver": "not built: step 3a; the replay uses a deterministic calculator, not the solver (D-004)",
    "tools": "not built: step 3a typed tools; the replay calls no tool",
    "agent": "not built: steps 4-5; no LLM or agent takes part in a replay",
}
_SRC = Path(__file__).resolve()

# ----------------------------------------------------------------------------- schema

T, OPT_T, STR, OPT_STR, INT, BOOL, DICT, STRS = "time", "time?", "str", "str?", "int", "bool", "dict", "strs"
COMMON = {"trace_schema_version": STR, "trace_id": STR, "run_id": STR, "scenario_id": STR, "seq": INT,
          "span_id": STR, "parent_span_id": OPT_STR, "kind": STR, "available_at": T}
_EVENT = {"event_id": STR, "event_type": STR, "subject": STR, "source": STR, "event_time": T,
          "payload": DICT, "evidence_ids": STRS}
FIELDS = {
    "run_start": {"world": STR, "synthetic": BOOL, "simulation_only": BOOL, "fixture_sha256": STR,
                  "code_version": DICT, "window": DICT, "time_basis": STR, "capabilities": DICT},
    "event": _EVENT,
    "approval": {**_EVENT, "approver": STR, "scripted": BOOL, "simulation_only": BOOL, "option": STR,
                 "order_id": STR},
    "simulated_action": {"action_type": STR, "order_id": STR, "approval_id": STR, "approved_at": T,
                         "effect_event_id": STR, "real_write": BOOL, "simulation_only": BOOL,
                         "evidence_ids": STRS},
    "outcome": {"line": STR, "work_order": STR, "outbound_load": STR, "qty": INT, "dock_cutoff": T,
                "outbound_ready_at": OPT_T, "cutoff_met": BOOL, "built_at_cutoff": INT, "short_at_cutoff": INT,
                "line_stop_min": INT, "unfinished_at_window_end": INT, "outcome_basis": STR,
                "customer_delivery": STR, "evidence_ids": STRS},
    "skip": {"phase": STR, "reason": STR},
    "error": {"error_type": STR, "message": STR},
    "run_end": {"status": STR, "record_count": INT, "event_count": INT, "writes": INT, "content_sha256": STR},
}
CAPABILITIES = {"llm": False, "solver": False, "tools": False, "real_writes": False}

# A replay failure is recorded with a fixed message and an allowlisted type name. The
# exception's own text is never recorded: free-form text (names, notes) matches no
# secret pattern, so redaction alone cannot keep it out.
ERROR_MESSAGE = "shared-world replay raised an exception; details are not recorded in the trace"
ERROR_TYPES = ("ValueError", "KeyError", "TypeError", "IndexError", "LookupError", "AttributeError",
               "ArithmeticError", "ZeroDivisionError", "AssertionError", "RuntimeError", "OSError",
               "FileNotFoundError", "UnicodeDecodeError", "Exception")


def error_type(exc: BaseException) -> str:
    """The exception's type name if it is a fixed built-in on ``ERROR_TYPES``, else ``Exception``."""
    name = type(exc).__name__
    return name if name in ERROR_TYPES and type(exc).__module__ == "builtins" else "Exception"


# Documented S1 event payloads: the only payload fields a trace may hold, per event type.
# A dict is an object with exactly these optional keys; _Map is an object keyed by fixture
# entity ids or S1 option names; LEAF is a scalar (null, bool, int, HH:MM or short token)
# or a list of tokens; BASIS is prose that must equal a ``basis`` text in the fixture.
# The emitter strips any other field before persistence; the validator rejects it.
class _Map:
    def __init__(self, spec):
        self.spec = spec


LEAF, BASIS = "leaf", "basis"
S1_OPTIONS = ("maintenance_repair",)
_PROJECTED = dict.fromkeys(("runout_at", "stop_min", "starved_min", "completed_at", "staged_at", "on_time",
                            "short_qty", "short_at_cutoff"), LEAF)
_DEADLINES = dict.fromkeys(("no_stop", "delivery"), LEAF)
_REPAIR = {**dict.fromkeys(("kind", "line", "synthetic", "repair_min", "verify_min", "resume_at"), LEAF),
           "approval_deadlines": _DEADLINES, "projected": _PROJECTED, "commitments": _Map(LEAF)}
_LINE = dict.fromkeys(("produced", "progress", "wip", "usable_stock"), LEAF)
PAYLOAD_FIELDS = {
    "window_open": dict.fromkeys(("start", "end"), LEAF),
    "window_close": {"line_status": _Map(LEAF), "produced": _Map(LEAF)},
    "line_started": _LINE, "line_resumed": _LINE, "line_completed": _LINE,
    "line_down": {**_LINE, "state": LEAF},
    "line_up": {**_LINE, "state": LEAF, "maintenance_order": LEAF},
    "arrived": dict.fromkeys(("at", "qty", "trailer"), LEAF),
    "received": dict.fromkeys(("held", "qty", "trailer"), LEAF),
    "released": dict.fromkeys(("qty", "trailer"), LEAF),
    "ready": dict.fromkeys(("qty", "stock", "trailer", "usable_qty"), LEAF),
    "loaded": dict.fromkeys(("from", "loaded_qty", "qty", "trailer"), LEAF),
    "pickup": dict.fromkeys(("eta", "qty", "trailer"), LEAF),
    "staging_started": {"qty": LEAF},
    "staged": dict.fromkeys(("qty", "trailer"), LEAF),
    "cutoff": dict.fromkeys(("evidence", "produced", "qty", "short_at_cutoff", "staged"), LEAF),
    "impact_derived": {**dict.fromkeys(("cause", "evidence", "line", "produced", "shortage"), LEAF),
                       "no_action": _PROJECTED,
                       "options": _Map({**_REPAIR, "order": LEAF, "duration_min": LEAF, "basis": BASIS})},
    "approval": {**_REPAIR, **dict.fromkeys(("option", "scripted", "simulation_only", "evidence"), LEAF)},
}
_TOKEN = re.compile(r"[A-Za-z0-9_.:-]{1,40}")
_HASH_FIELDS = {"trace_id", "fixture_sha256", "content_sha256", "shared_world_sha256", "trace_emitter_sha256"}

_SENSITIVE_KEY = re.compile(r"(?i)(pass(word|wd)?|secret|token|api[_-]?key|authori[sz]ation|cookie|credential"
                            r"|private[_-]?key|session|e-?mail)")
_SENSITIVE_VALUE = [
    re.compile(r"[^\s@]+@[^\s@]+\.[^\s@]+"),                                   # e-mail address
    re.compile(r"(?i)\bbearer\s+\S+"),                                         # auth header
    re.compile(r"(?i)(api[_-]?key|token|secret|passw(or)?d)\s*[=:]"),          # key=value secrets
    re.compile(r"\b(sk|ghp|gho|xox[bp])[-_][A-Za-z0-9_-]{8,}"),                # vendor-style keys
    re.compile(r"(^|[\s'\"=])(/home/|/root/|/Users/|[A-Za-z]:\\)|\.env\b"),    # local paths, .env
    re.compile(r"[A-Za-z0-9+/_=-]{40,}"),                                      # long opaque tokens
]


# ----------------------------------------------------------------------------- helpers

def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canon(rec: dict) -> str:
    return json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def redact(text: str, limit: int = 200) -> str:
    """Best-effort scrub (secrets, e-mails, paths, long tokens; bounded length) for CLI
    stderr only. Trace content never relies on it: see ``ERROR_MESSAGE``."""
    out = str(text)
    out = re.sub(r"(?i)(api[_-]?key|token|secret|passw(or)?d|bearer)\s*[=:\s]\s*\S+", "[redacted]", out)
    out = re.sub(r"(?:[A-Za-z]:\\|/)[^\s'\"]+", "[path]", out)
    for pat in _SENSITIVE_VALUE:
        out = pat.sub("[redacted]", out)
    return out[:limit]


def _fixture() -> dict:
    return json.loads(sw.FIXTURE_PATH.read_text(encoding="utf-8"))


def _window() -> dict:
    ents = _fixture()["entities"]
    win = ents[sw._one(ents, "demo_window")]
    return {"start": win["start"], "end": win["end"]}


def _documented() -> tuple:
    """(allowed map keys, allowed basis texts) from the fixture."""
    fx, bases = _fixture(), set()

    def walk(v):
        if isinstance(v, dict):
            for k, x in v.items():
                if k == "basis" and isinstance(x, str):
                    bases.add(x)
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
    walk(fx)
    return set(fx["entities"]) | set(S1_OPTIONS), bases


def _leaf_ok(v) -> bool:
    if v is None or isinstance(v, (bool, int)):
        return True
    if isinstance(v, str):
        return bool(_TOKEN.fullmatch(v))
    return isinstance(v, list) and all(isinstance(x, str) and _TOKEN.fullmatch(x) for x in v)


def _payload(value, spec, where, problems, documented):
    """Project ``value`` onto the documented payload ``spec``: unknown fields are dropped
    from the result and reported. Problems name only documented paths, never content."""
    keys, bases = documented
    if isinstance(spec, (dict, _Map)):
        if not isinstance(value, dict):
            problems.append(f"{where}: payload object expected")
            return value
        out = {}
        for k, v in value.items():
            if isinstance(spec, _Map):
                if k not in keys:
                    problems.append(f"{where}: undocumented payload key")
                    continue
                out[k] = _payload(v, spec.spec, f"{where}.*", problems, documented)
            elif k not in spec:
                problems.append(f"{where}: undocumented payload field")
            else:
                out[k] = _payload(v, spec[k], f"{where}.{k}", problems, documented)
        return out
    if spec == BASIS:
        if value not in bases:
            problems.append(f"{where}: payload text is not a documented fixture basis")
    elif not _leaf_ok(value):
        problems.append(f"{where}: payload value is not a scalar or short token")
    return value


def project_payload(event_type, payload, documented=None) -> dict:
    """The documented S1 fields of an event payload; everything else is stripped."""
    spec = PAYLOAD_FIELDS.get(event_type)
    if spec is None:
        return {}
    return _payload(payload, spec, "payload", [], documented or _documented())


# ----------------------------------------------------------------------------- emitter

def build_records(path) -> list:
    """Trace records for one S1 replay run, in memory (no run_end; ``serialize`` seals it)."""
    if not isinstance(path, str) or path not in S1_PATHS:
        raise ValueError(f"S1 trace path must be one of {S1_PATHS}")
    fixture_sha = _sha256(sw.FIXTURE_PATH.read_bytes())
    code = {"shared_world_sha256": _sha256(Path(sw.__file__).resolve().read_bytes()),
            "trace_emitter_sha256": _sha256(_SRC.read_bytes())}
    trace_id = _sha256("|".join([SCHEMA_VERSION, SCENARIO_ID, path, fixture_sha, code["shared_world_sha256"],
                                 code["trace_emitter_sha256"]]).encode())[:32]
    window = _window()
    recs = []

    def add(kind, available_at, parent=ROOT_SPAN, **fields):
        seq = len(recs)
        rec = {"trace_schema_version": SCHEMA_VERSION, "trace_id": trace_id, "run_id": path,
               "scenario_id": SCENARIO_ID, "seq": seq, "span_id": f"sp-{seq:04d}", "parent_span_id": parent,
               "kind": kind, "available_at": available_at, **fields}
        recs.append(rec)
        return rec

    add("run_start", window["start"], parent=None, world=sw.WORLD, synthetic=True, simulation_only=True,
        fixture_sha256=fixture_sha, code_version=code, window=window, time_basis=TIME_BASIS,
        capabilities=dict(CAPABILITIES))
    try:
        result = sw.replay(path)
    except Exception as exc:  # a run that errors is a recorded fail, never dropped
        # Fixed message and allowlisted type only: the exception text is never recorded.
        add("error", window["start"], error_type=error_type(exc), message=ERROR_MESSAGE)
        _add_skips(add, window["end"])
        return recs

    documented = _documented()
    approvals = {}
    for e in result["events"]:
        payload = project_payload(e["type"], e["payload"], documented)  # undocumented fields stripped
        common = dict(event_id=e["id"], event_type=e["type"], subject=e["subject"], source=e["source"],
                      event_time=e["t"], payload=payload, evidence_ids=list(payload.get("evidence", [])))
        if e["type"] == "approval":
            p = payload
            approvals[e["subject"]] = add("approval", e["t"], approver=e["source"], scripted=p.get("scripted") is True,
                                          simulation_only=p.get("simulation_only") is True,
                                          option=p["option"], order_id=e["subject"], **common)
            continue
        ev = add("event", e["t"], **common)
        order = payload.get("maintenance_order") if e["type"] == "line_up" else None
        if order is not None:
            appr = approvals.get(order)
            if appr is None:
                raise ValueError(f"maintenance order {order} has no scripted approval in the replay")
            add("simulated_action", e["t"], parent=appr["span_id"], action_type=appr["option"], order_id=order,
                approval_id=appr["event_id"], approved_at=appr["event_time"], effect_event_id=ev["event_id"],
                real_write=False, simulation_only=True, evidence_ids=[appr["event_id"], ev["event_id"]])

    ents, end = result["entities"], window["end"]
    for lid in LINES:
        oid = sw._outbound_of(ents, lid)
        out, lo = ents[oid], result["line_outcomes"][lid]
        cut = next(e for e in result["events"] if e["type"] == "cutoff" and e["subject"] == oid)
        staged = [e["id"] for e in result["events"] if e["type"] == "staged" and e["subject"] == oid]
        evidence = list(dict.fromkeys([cut["id"], *cut["payload"]["evidence"], *staged]))
        add("outcome", end, line=lid, work_order=out["work_order"], outbound_load=oid, qty=out["qty"],
            dock_cutoff=out["cutoff"], outbound_ready_at=lo["outbound_ready_at"], cutoff_met=lo["on_time"],
            built_at_cutoff=cut["payload"]["produced"], short_at_cutoff=cut["payload"]["short_at_cutoff"],
            line_stop_min=lo["line_stop_min"], unfinished_at_window_end=lo["short_qty"],
            outcome_basis=OUTCOME_BASIS, customer_delivery=NOT_MODELLED, evidence_ids=evidence)
    _add_skips(add, end)
    return recs


def _add_skips(add, at):
    for phase, reason in SKIPS.items():
        add("skip", at, phase=phase, reason=reason)


def serialize(records: list) -> str:
    """Canonical JSONL closed by a run_end record with an integrity digest (not a
    signature). Status is capture status, derived from content: any error record makes
    the run a ``fail``, otherwise ``pass`` (cutoff results live in the outcome records).
    Writes are always 0 (replays never write)."""
    body = [r for r in records if r.get("kind") != "run_end"]
    lines = [_canon(r) + "\n" for r in body]
    first = body[0] if body else {}
    n = len(body)
    end = {"trace_schema_version": SCHEMA_VERSION, "trace_id": first.get("trace_id", ""),
           "run_id": first.get("run_id", ""), "scenario_id": SCENARIO_ID, "seq": n, "span_id": f"sp-{n:04d}",
           "parent_span_id": ROOT_SPAN, "kind": "run_end",
           "available_at": max((r["available_at"] for r in body if isinstance(r.get("available_at"), str)),
                               default="00:00"),
           "status": "fail" if any(r.get("kind") == "error" for r in body) else "pass",
           "record_count": n + 1, "event_count": sum(r.get("kind") in ("event", "approval") for r in body),
           "writes": 0, "content_sha256": _sha256("".join(lines).encode())}
    return "".join(lines) + _canon(end) + "\n"


# ----------------------------------------------------------------------------- validator

def _no_dupes(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate key")
    return dict(pairs)


def _bad_const(name):
    raise ValueError(f"non-finite number {name}")


def _is_time(v) -> bool:
    try:
        sw.to_min(v)
        return True
    except (TypeError, ValueError):
        return False


def _type_ok(v, spec) -> bool:
    if spec == STR:
        return isinstance(v, str)
    if spec == OPT_STR:
        return v is None or isinstance(v, str)
    if spec == INT:
        return isinstance(v, int) and not isinstance(v, bool)
    if spec == BOOL:
        return isinstance(v, bool)
    if spec == DICT:
        return isinstance(v, dict)
    if spec == STRS:
        return isinstance(v, list) and all(isinstance(x, str) for x in v)
    if spec == T:
        return _is_time(v)
    if spec == OPT_T:
        return v is None or _is_time(v)
    raise AssertionError(spec)


def _scan(value, where, problems):
    """Sensitive keys or values anywhere in a record (hash fields excepted)."""
    if isinstance(value, dict):
        for k, v in value.items():
            if not isinstance(k, str) or _SENSITIVE_KEY.search(k):
                problems.append(f"{where}: sensitive key at {where}.{k}")
            elif k not in _HASH_FIELDS:
                _scan(v, f"{where}.{k}", problems)
    elif isinstance(value, list):
        for i, v in enumerate(value):
            _scan(v, f"{where}[{i}]", problems)
    elif isinstance(value, str) and any(p.search(value) for p in _SENSITIVE_VALUE):
        problems.append(f"sensitive value at {where}")


def _schema(rec, i, documented) -> list:
    problems = []
    if not isinstance(rec, dict):
        return [f"line {i}: not a JSON object"]
    kind = rec.get("kind")
    if kind not in FIELDS:
        return [f"line {i}: unknown kind"]
    spec = {**COMMON, **FIELDS[kind]}
    for f, t in spec.items():
        if f not in rec:
            problems.append(f"line {i}: missing required field {f}")
        elif not _type_ok(rec[f], t):
            problems.append(f"line {i}: field {f} has the wrong type or format")
    for f in rec:
        if f not in spec:
            problems.append(f"line {i}: unknown field {f!r:.40}")
    if rec.get("trace_schema_version") != SCHEMA_VERSION:
        problems.append(f"line {i}: trace_schema_version is not {SCHEMA_VERSION}")
    if kind in ("event", "approval") and isinstance(rec.get("payload"), dict):
        spec = PAYLOAD_FIELDS.get(rec.get("event_type"))
        if spec is None:
            problems.append(f"line {i}: event_type has no documented S1 payload")
        else:
            _payload(rec["payload"], spec, f"line {i}: payload", problems, documented)
    if kind == "error" and (rec.get("message") != ERROR_MESSAGE or rec.get("error_type") not in ERROR_TYPES):
        problems.append(f"line {i}: error record must carry the fixed message and an allowlisted error_type")
    _scan(rec, f"line {i}", problems)
    return problems


def validate_text(text) -> list:
    """Problems with a serialized trace; [] means valid. Messages never echo field values."""
    if not isinstance(text, str) or not text:
        return ["empty trace"]
    if not text.endswith("\n"):
        return ["trace must end with a newline (truncated?)"]
    lines = text[:-1].split("\n")
    recs, problems = [], []
    for i, line in enumerate(lines):
        try:
            rec = json.loads(line, object_pairs_hook=_no_dupes, parse_constant=_bad_const)
        except ValueError:
            return [f"line {i}: not valid JSON (or duplicate keys)"]
        if not isinstance(rec, dict) or _canon(rec) != line:
            return [f"line {i}: not a canonical JSON object"]
        recs.append(rec)
    documented = _documented()
    for i, rec in enumerate(recs):
        problems += _schema(rec, i, documented)
    if problems:
        return problems
    return _semantics(recs, lines)


def _semantics(recs, lines) -> list:
    P = []
    start, end = recs[0], recs[-1]
    if start["kind"] != "run_start" or start["parent_span_id"] is not None or start["seq"] != 0:
        P.append("first record must be the run_start root span")
    if end["kind"] != "run_end":
        P.append("incomplete trace: last record must be run_end")
        return P
    if sum(r["kind"] in ("run_start", "run_end") for r in recs) != 2:
        P.append("exactly one run_start and one run_end are required")
    digest = _sha256("".join(line + "\n" for line in lines[:-1]).encode())
    if end["content_sha256"] != digest:
        P.append("content digest mismatch: trace was modified after it was written")
    if end["record_count"] != len(recs):
        P.append("record_count does not match the number of records")
    if start["kind"] == "run_start":
        if start["scenario_id"] != SCENARIO_ID or start["run_id"] not in S1_PATHS:
            P.append("run_start: scenario/run is not an S1 run")
        if not re.fullmatch(r"[0-9a-f]{64}", start["fixture_sha256"]):
            P.append("run_start: fixture_sha256 is not a SHA-256 hex digest")
        cv = start["code_version"]
        if set(cv) != {"shared_world_sha256", "trace_emitter_sha256"} or not all(
                isinstance(v, str) and re.fullmatch(r"[0-9a-f]{64}", v) for v in cv.values()):
            P.append("run_start: code_version must hold two SHA-256 digests")
        if start["capabilities"] != CAPABILITIES or start["synthetic"] is not True or \
                start["simulation_only"] is not True:
            P.append("run_start: a replay trace must be synthetic, simulation-only, with no llm/solver/tools/writes")
        win = start["window"]
        if set(win) != {"start", "end"} or not all(_is_time(v) for v in win.values()):
            P.append("run_start: window must be {start, end} HH:MM")
            win = {"start": "00:00", "end": "23:59"}
    else:
        win = {"start": "00:00", "end": "23:59"}
    lo, hi = sw.to_min(win["start"]), sw.to_min(win["end"])

    spans, events, approvals, prev_t = {}, {}, {}, lo
    for i, r in enumerate(recs):
        where = f"seq {i}"
        if r["seq"] != i:
            P.append(f"line {i}: seq must be {i} (records missing or reordered)")
        if r["span_id"] != f"sp-{i:04d}" or r["span_id"] in spans:
            P.append(f"{where}: span_id must be unique and stable (sp-{i:04d})")
        if (r["trace_id"], r["run_id"], r["scenario_id"]) != (start["trace_id"], start["run_id"],
                                                                start["scenario_id"]):
            P.append(f"{where}: trace_id/run_id/scenario_id differ from run_start")
        if i and r["parent_span_id"] not in spans:
            P.append(f"{where}: parent_span_id does not name an earlier span")
        t = sw.to_min(r["available_at"])
        if not lo <= t <= hi:
            P.append(f"{where}: available_at outside the demo window")
        if t < prev_t:
            P.append(f"{where}: records out of order (available_at went backwards)")
        prev_t = max(prev_t, t)
        if "event_time" in r and sw.to_min(r["event_time"]) > t:
            P.append(f"{where}: event_time is later than available_at")
        for ev in r.get("evidence_ids", []):
            src = events.get(ev)
            if src is None or sw.to_min(src["available_at"]) > t:
                P.append(f"{where}: evidence {ev!r:.60} was not previously available")
        if r["kind"] in ("event", "approval"):
            if r["event_id"] in events:
                P.append(f"{where}: duplicate event_id")
            if r["kind"] == "event" and r["event_type"] == "approval":
                P.append(f"{where}: an approval event must be an approval record")
            if r["evidence_ids"] != list(r["payload"].get("evidence", [])):
                P.append(f"{where}: evidence_ids differ from the event's own evidence")
            events[r["event_id"]] = r
        if r["kind"] == "approval":
            if r["event_type"] != "approval" or r["approver"] != APPROVER or r["source"] != APPROVER:
                P.append(f"{where}: approval must come from the {APPROVER}")
            if r["scripted"] is not True or r["simulation_only"] is not True:
                P.append(f"{where}: approval must be scripted and simulation_only")
            if r["order_id"] != r["subject"] or not r["evidence_ids"]:
                P.append(f"{where}: approval must name its order and cite evidence")
            approvals[r["event_id"]] = r
        if r["kind"] == "simulated_action":
            P += _check_action(r, where, approvals, events, spans)
        spans[r["span_id"]] = r

    for aid in approvals:
        if not any(r["kind"] == "simulated_action" and r["approval_id"] == aid for r in recs):
            P.append(f"approval {aid!r:.60} has no linked simulated action")
    P += _check_end(recs, end, events)
    return P


def _check_action(r, where, approvals, events, spans) -> list:
    P = []
    appr = approvals.get(r["approval_id"])
    if appr is None:
        return [f"{where}: simulated action has no earlier approval (approval_id unknown)"]
    if r["approved_at"] != appr["event_time"] or sw.to_min(r["approved_at"]) > sw.to_min(r["available_at"]):
        P.append(f"{where}: approval time does not match its approval or follows the action")
    if r["order_id"] != appr["order_id"] or r["action_type"] != appr["option"]:
        P.append(f"{where}: action does not match its approval's order/option")
    if r["parent_span_id"] != appr["span_id"]:
        P.append(f"{where}: action parent must be its approval span")
    eff = events.get(r["effect_event_id"])
    if eff is None or eff["payload"].get("maintenance_order") != r["order_id"] or \
            eff["event_time"] != r["available_at"]:
        P.append(f"{where}: effect_event_id does not name this order's earlier effect event")
    if r["approval_id"] not in r["evidence_ids"]:
        P.append(f"{where}: action must cite its approval as evidence")
    if r["real_write"] is not False or r["simulation_only"] is not True:
        P.append(f"{where}: real_write must be false and simulation_only true")
    return P


def _check_end(recs, end, events) -> list:
    P = []
    errors = [r for r in recs if r["kind"] == "error"]
    outcomes = {}
    for r in recs:
        if r["kind"] == "outcome":
            if r["line"] in outcomes:
                P.append(f"duplicate outcome for {r['line']!r:.20}")
            outcomes[r["line"]] = r
    expected = "fail" if errors else "pass"
    if end["status"] != expected:
        P.append(f"run_end status must be {expected!r} for this content")
    if end["writes"] != 0:
        P.append("run_end: a replay trace records no writes")
    if end["event_count"] != len(events):
        P.append("run_end: event_count does not match the event records")
    if {r["phase"] for r in recs if r["kind"] == "skip"} != set(SKIPS):
        P.append("skip records must cover exactly the solver, tools and agent phases")
    if not errors:
        if not events:
            P.append("a passing trace must contain the replay events")
        if set(outcomes) != set(LINES):
            P.append(f"a passing trace needs one outcome per line {LINES}")
    elif outcomes or events:
        P.append("a failed run must not report events or outcomes")
    for lid, o in outcomes.items():
        P += _check_outcome(o, events)
    return P


def _check_outcome(o, events) -> list:
    w, P = f"outcome {o['line']!r:.20}", []
    ready = o["outbound_ready_at"]
    met = ready is not None and sw.to_min(ready) <= sw.to_min(o["dock_cutoff"])
    if o["cutoff_met"] != met:
        P.append(f"{w}: cutoff_met disagrees with outbound_ready_at and dock_cutoff")
    if met and o["short_at_cutoff"] != 0:
        P.append(f"{w}: outcome met the cutoff but reports a shortfall")
    if not met and (o["short_at_cutoff"] <= 0 or o["built_at_cutoff"] + o["short_at_cutoff"] != o["qty"]):
        P.append(f"{w}: outcome missed the cutoff but built + short != qty")
    if min(o["qty"], o["built_at_cutoff"], o["line_stop_min"], o["unfinished_at_window_end"]) < 0:
        P.append(f"{w}: outcome counts must not be negative")
    if o["outcome_basis"] != OUTCOME_BASIS:
        P.append(f"{w}: outcome_basis must be {OUTCOME_BASIS}")
    if o["customer_delivery"] != NOT_MODELLED:
        P.append(f"{w}: customer_delivery must be {NOT_MODELLED!r}; the replay stops at the dock cutoff")
    cut = [events[e] for e in o["evidence_ids"] if e in events and events[e]["event_type"] == "cutoff"
           and events[e]["subject"] == o["outbound_load"]]
    if len(cut) != 1:
        P.append(f"{w}: outcome must cite its outbound load's cutoff event")
    else:
        c = cut[0]
        if (c["event_time"], c["payload"].get("staged"), c["payload"].get("short_at_cutoff"),
                c["payload"].get("produced")) != (o["dock_cutoff"], o["cutoff_met"], o["short_at_cutoff"],
                                                  o["built_at_cutoff"]):
            P.append(f"{w}: outcome disagrees with its cited cutoff event")
    if ready is not None and not any(events[e]["event_type"] == "staged" and events[e]["event_time"] == ready
                                     and events[e]["subject"] == o["outbound_load"]
                                     for e in o["evidence_ids"] if e in events):
        P.append(f"{w}: an outcome with an outbound_ready_at must cite its staged event")
    return P


# ----------------------------------------------------------------------------- writing

def write_trace(path, out, overwrite: bool = False) -> str:
    """Build, validate, then write one trace. Nothing is written if validation fails;
    an existing file is kept unless ``overwrite``. Returns the content digest."""
    text = serialize(build_records(path))
    problems = validate_text(text)
    if problems:
        raise ValueError("trace failed validation; nothing written: " + "; ".join(problems[:5]))
    out = Path(out)
    fd, tmp = tempfile.mkstemp(prefix=".s1-trace-", suffix=".tmp", dir=out.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        if overwrite:
            os.replace(tmp, out)
        else:
            os.link(tmp, out)  # atomic; raises FileExistsError instead of overwriting
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return json.loads(text.splitlines()[-1])["content_sha256"]


def _local_out(value: str) -> Path:
    if "://" in value or value.startswith("\\\\"):
        raise ValueError("--out must be a local file path")
    p = Path(value)
    if not p.parent.is_dir():
        raise ValueError("--out directory does not exist")
    if p.is_dir():
        raise ValueError("--out must name a file, not a directory")
    return p


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        prog="python3 -m plant.s1_trace",
        description="S1 local JSONL traces of the shared-world replay (normal, line_a_outage, line_a_repair). "
                    "Local files only; no network, export, solver, tools, agents or writes to the plant.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    em = sub.add_parser("emit", help="replay one S1 run and write its validated trace")
    em.add_argument("path", choices=S1_PATHS)
    em.add_argument("--out", required=True, metavar="FILE", help="local output file (must not exist)")
    em.add_argument("--overwrite", action="store_true", help="replace an existing file")
    va = sub.add_parser("validate", help="validate trace files; prints a JSON report")
    va.add_argument("files", nargs="+", metavar="FILE")
    args = ap.parse_args(argv)

    if args.cmd == "emit":
        try:
            out = _local_out(args.out)
            digest = write_trace(args.path, out, overwrite=args.overwrite)
        except FileExistsError:
            print("error: output file exists; choose a new path or pass --overwrite", file=sys.stderr)
            return 2
        except (OSError, ValueError) as exc:
            print(f"error: {redact(exc)}", file=sys.stderr)
            return 2
        last = json.loads(out.read_text(encoding="utf-8").splitlines()[-1])
        json.dump({"path": args.path, "out": str(out), "status": last["status"],
                   "records": last["record_count"], "content_sha256": digest}, sys.stdout)
        sys.stdout.write("\n")
        return 0 if last["status"] == "pass" else 1

    report, ok = [], True
    for f in args.files:
        try:
            text = Path(f).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            text, problems = None, ["cannot read file as UTF-8 text"]
        else:
            problems = validate_text(text)
        last = {}
        if not problems:
            last = json.loads(text.splitlines()[-1])
        ok = ok and not problems
        report.append({"file": f, "valid": not problems, "status": last.get("status"),
                       "run_id": last.get("run_id"), "records": last.get("record_count"),
                       "content_sha256": last.get("content_sha256"), "problems": problems})
    json.dump(report, sys.stdout, indent=2)
    sys.stdout.write("\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

"""Tests for the S1 local trace emitter and validator: plant.s1_trace.

Scope (Jing, 2026-12-14): S1 replay accepted; trace system only. Traces wrap the
actual shared-world replay results for ``normal``, ``line_a_outage`` and
``line_a_repair``. No evals, S2, deployment, UI or export. Nothing here changes the
simulation or the server.

Expected interface
------------------
    st.SCHEMA_VERSION            str, recorded on every record
    st.S1_PATHS                  ("normal", "line_a_outage", "line_a_repair")
    st.build_records(path)       list of record dicts (in memory, nothing written)
    st.serialize(records)        canonical JSONL text (sealed with a digest)
    st.validate_text(text)       list of problems ([] = valid)
    st.write_trace(path, out, overwrite=False) -> digest; validates before writing
    st.main(argv)                CLI: ``emit <path> --out FILE`` / ``validate FILE...``

Run from the repo root:
    python3 -B -m unittest plant.tests.test_s1_trace -v
"""

import contextlib
import hashlib
import importlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

try:
    st = importlib.import_module("plant.s1_trace")
    IMPORT_ERROR = None
except ImportError as exc:  # RED until built
    st, IMPORT_ERROR = None, exc

import plant.shared_world as sw  # noqa: E402

S1 = ("normal", "line_a_outage", "line_a_repair")
FIXTURE = REPO / "plant" / "shared-world.json"

# Section 4g rows: (stop min, ready at, cutoff met, short at cutoff, unfinished at 17:00)
EXPECTED_A = {
    "normal": (0, "15:20", True, 0, 0),
    "line_a_outage": (300, None, False, 90, 90),
    "line_a_repair": (45, "16:05", False, 8, 0),
}


def _lines(text):
    return [json.loads(x) for x in text.splitlines()]


def _reseal(records):
    """Re-serialize tampered records with a fresh, correct digest. The digest is an
    integrity check, not authentication, so a forger can do this; the semantic checks
    must still catch the tampering."""
    body = [r for r in records if r["kind"] != "run_end"]
    return st.serialize(body)


class _Base(unittest.TestCase):
    def setUp(self):
        if IMPORT_ERROR is not None:
            self.fail(f"plant.s1_trace not importable: {IMPORT_ERROR}")

    _cache = {}

    def text(self, path):
        if path not in self._cache:
            self._cache[path] = st.serialize(st.build_records(path))
        return self._cache[path]

    def recs(self, path):
        return _lines(self.text(path))


class TestValidTraces(_Base):
    def test_all_three_paths_validate(self):
        for p in S1:
            with self.subTest(path=p):
                self.assertEqual(st.validate_text(self.text(p)), [])

    def test_only_s1_paths(self):
        self.assertEqual(tuple(st.S1_PATHS), S1)
        for bad in ("tier2_wait", "trailer_delay", "S2", "", None):
            with self.subTest(path=bad), self.assertRaises(ValueError):
                st.build_records(bad)

    def test_identity_and_versions(self):
        fx_hash = hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
        for p in S1:
            recs = self.recs(p)
            start = recs[0]
            self.assertEqual(start["kind"], "run_start")
            self.assertEqual(start["scenario_id"], "S1")
            self.assertEqual(start["run_id"], p)
            self.assertEqual(start["fixture_sha256"], fx_hash)
            self.assertRegex(start["code_version"]["shared_world_sha256"], r"^[0-9a-f]{64}$")
            self.assertRegex(start["code_version"]["trace_emitter_sha256"], r"^[0-9a-f]{64}$")
            self.assertIsNone(start["parent_span_id"])
            for r in recs:
                self.assertEqual(r["trace_schema_version"], st.SCHEMA_VERSION)
                self.assertEqual(r["trace_id"], start["trace_id"])
                self.assertEqual(r["run_id"], p)
            self.assertEqual([r["seq"] for r in recs], list(range(len(recs))))
            self.assertEqual(recs[-1]["kind"], "run_end")
            self.assertEqual(recs[-1]["status"], "pass")

    def test_trace_ids_differ_per_run(self):
        self.assertEqual(len({self.recs(p)[0]["trace_id"] for p in S1}), 3)

    def test_every_replay_event_in_replay_order(self):
        for p in S1:
            events = sw.replay(p)["events"]
            traced = [r for r in self.recs(p) if r["kind"] in ("event", "approval")]
            self.assertEqual([r["event_id"] for r in traced], [e["id"] for e in events])
            for r, e in zip(traced, events):
                self.assertEqual((r["event_type"], r["subject"], r["source"]), (e["type"], e["subject"], e["source"]))
                self.assertEqual(r["event_time"], e["t"])
                self.assertEqual(r["available_at"], e["t"])
                self.assertEqual(r["payload"], e["payload"])

    def test_times_non_decreasing(self):
        for p in S1:
            times = [sw.to_min(r["available_at"]) for r in self.recs(p)]
            self.assertEqual(times, sorted(times))

    def test_evidence_only_previously_available(self):
        for p in S1:
            seen = {}
            for r in self.recs(p):
                for ev in r.get("evidence_ids", []):
                    self.assertIn(ev, seen, f"{p}: {r['span_id']} cites unseen {ev}")
                    self.assertLessEqual(sw.to_min(seen[ev]), sw.to_min(r["available_at"]))
                if "event_id" in r:
                    seen[r["event_id"]] = r["available_at"]

    def test_impact_cites_fault(self):
        for p in ("line_a_outage", "line_a_repair"):
            imp = next(r for r in self.recs(p) if r.get("event_type") == "impact_derived")
            self.assertEqual(imp["evidence_ids"], ["E1200-line_down-LINE-A"])


class TestApprovalAndAction(_Base):
    def test_repair_approval_linked_to_simulated_action(self):
        recs = self.recs("line_a_repair")
        appr = [r for r in recs if r["kind"] == "approval"]
        acts = [r for r in recs if r["kind"] == "simulated_action"]
        self.assertEqual(len(appr), 1)
        self.assertEqual(len(acts), 1)
        a, act = appr[0], acts[0]
        self.assertEqual(a["event_time"], "12:10")
        self.assertEqual(a["approver"], "SCRIPTED_APPROVER")
        self.assertIs(a["scripted"], True)
        self.assertIs(a["simulation_only"], True)
        self.assertEqual(a["option"], "maintenance_repair")
        self.assertEqual(a["evidence_ids"], ["E1200-impact_derived-LINE-A"])
        self.assertEqual(act["approval_id"], a["event_id"])
        self.assertEqual(act["order_id"], "MWO-A-0001")
        self.assertEqual((act["approved_at"], act["available_at"]), ("12:10", "12:45"))
        self.assertEqual(act["effect_event_id"], "E1245-line_up-LINE-A")
        self.assertIs(act["real_write"], False)
        self.assertIn(a["event_id"], act["evidence_ids"])
        self.assertEqual(recs[-1]["writes"], 0)

    def test_no_approval_or_action_without_response(self):
        for p in ("normal", "line_a_outage"):
            kinds = {r["kind"] for r in self.recs(p)}
            self.assertNotIn("approval", kinds)
            self.assertNotIn("simulated_action", kinds)

    def test_no_fabricated_solver_tool_or_ai(self):
        for p in S1:
            recs = self.recs(p)
            self.assertFalse({"tool_call", "solver_verdict", "decision", "write"} & {r["kind"] for r in recs})
            skips = {r["phase"]: r for r in recs if r["kind"] == "skip"}
            self.assertEqual(set(skips), {"solver", "tools", "agent"})
            for s in skips.values():
                self.assertTrue(s["reason"])
            start = recs[0]
            self.assertEqual(start["capabilities"], {"llm": False, "solver": False, "tools": False,
                                                     "real_writes": False})


class TestOutcomes(_Base):
    def outcomes(self, p):
        return {r["line"]: r for r in self.recs(p) if r["kind"] == "outcome"}

    def test_line_a_rows(self):
        for p, (stop, ready, met, short, unfinished) in EXPECTED_A.items():
            with self.subTest(path=p):
                o = self.outcomes(p)["LINE-A"]
                self.assertEqual((o["line_stop_min"], o["outbound_ready_at"], o["cutoff_met"],
                                  o["short_at_cutoff"], o["unfinished_at_window_end"]),
                                 (stop, ready, met, short, unfinished))
                self.assertEqual((o["outbound_load"], o["dock_cutoff"], o["work_order"]),
                                 ("OUT-0920", "15:30", "WO-A-001"))
                self.assertIn("E1530-cutoff-OUT-0920", o["evidence_ids"])
                if ready:
                    self.assertIn(f"E{ready.replace(':', '')}-staged-OUT-0920", o["evidence_ids"])

    def test_line_b_unaffected(self):
        for p in S1:
            o = self.outcomes(p)["LINE-B"]
            self.assertEqual((o["line_stop_min"], o["outbound_ready_at"], o["cutoff_met"], o["short_at_cutoff"],
                              o["outbound_load"], o["dock_cutoff"]), (0, "11:50", True, 0, "OUT-0944", "12:00"))

    def test_pass_means_captured_not_cutoff_met(self):
        for p in ("line_a_outage", "line_a_repair"):
            with self.subTest(path=p):
                recs = self.recs(p)
                self.assertEqual(recs[-1]["status"], "pass")
                self.assertIs(self.outcomes(p)["LINE-A"]["cutoff_met"], False)

    def test_cutoff_is_not_customer_delivery(self):
        for p in S1:
            for o in self.outcomes(p).values():
                self.assertEqual(o["customer_delivery"], "not_modelled")
                self.assertEqual(o["outcome_basis"], "outbound_readiness_vs_dock_cutoff")


class TestReproducibility(_Base):
    def test_repeat_runs_byte_identical(self):
        for p in S1:
            self.assertEqual(st.serialize(st.build_records(p)), self.text(p))

    def test_digest_covers_content(self):
        # Integrity check only: TestTampering._reseal shows anyone can recompute it.
        text = self.text("line_a_repair")
        lines = text.splitlines(keepends=True)
        end = json.loads(lines[-1])
        self.assertEqual(end["content_sha256"], hashlib.sha256("".join(lines[:-1]).encode()).hexdigest())
        self.assertEqual(end["record_count"], len(lines))

    def test_no_wall_clock(self):
        for r in self.recs("normal"):
            self.assertFalse({"wall_clock", "created_at", "timestamp"} & set(r))


class TestTampering(_Base):
    def test_edit_without_reseal_fails_digest(self):
        text = self.text("line_a_repair").replace('"short_at_cutoff":8', '"short_at_cutoff":0', 1)
        self.assertTrue(any("digest" in p for p in st.validate_text(text)))

    def test_dropped_line_fails(self):
        lines = self.text("normal").splitlines(keepends=True)
        self.assertNotEqual(st.validate_text("".join(lines[:3] + lines[4:])), [])

    def test_truncated_trace_fails(self):
        lines = self.text("normal").splitlines(keepends=True)
        self.assertNotEqual(st.validate_text("".join(lines[:-1])), [])

    def _expect(self, records, needle):
        problems = st.validate_text(_reseal(records))
        self.assertTrue(any(needle in p for p in problems), problems)

    def test_unlinked_action_fails(self):
        recs = [r for r in self.recs("line_a_repair") if r["kind"] != "approval"]
        self._expect(recs, "approval")

    def test_action_before_approval_fails(self):
        recs = self.recs("line_a_repair")
        for r in recs:
            if r["kind"] == "simulated_action":
                r["approved_at"] = "12:50"
        self._expect(recs, "approval")

    def test_unscripted_approval_fails(self):
        recs = self.recs("line_a_repair")
        for r in recs:
            if r["kind"] == "approval":
                r["scripted"] = False
        self._expect(recs, "scripted")

    def test_real_write_fails(self):
        recs = self.recs("line_a_repair")
        for r in recs:
            if r["kind"] == "simulated_action":
                r["real_write"] = True
        self._expect(recs, "real_write")

    def test_future_evidence_fails(self):
        recs = self.recs("line_a_repair")
        for r in recs:
            if r.get("event_type") == "impact_derived":
                r["evidence_ids"] = ["E1245-line_up-LINE-A"]
        self._expect(recs, "evidence")

    def test_missing_required_field_fails(self):
        recs = self.recs("normal")
        del recs[2]["available_at"]
        self._expect(recs, "available_at")

    def test_wrong_type_fails(self):
        recs = self.recs("normal")
        recs[2]["seq"] = "2"
        self._expect(recs, "seq")

    def test_unknown_field_fails(self):
        recs = self.recs("normal")
        recs[2]["raw"] = "x"
        self._expect(recs, "unknown field")

    def test_bad_parent_fails(self):
        recs = self.recs("normal")
        recs[3]["parent_span_id"] = "sp-9999"
        self._expect(recs, "parent")

    def test_out_of_order_time_fails(self):
        recs = self.recs("normal")
        recs[3]["available_at"] = "16:59"
        recs[3]["event_time"] = "16:59"
        self._expect(recs, "order")

    def test_event_time_after_available_fails(self):
        recs = self.recs("normal")
        recs[3]["event_time"] = "16:59"
        self._expect(recs, "event_time")

    def test_missing_outcome_fails(self):
        recs = [r for r in self.recs("normal") if not (r["kind"] == "outcome" and r["line"] == "LINE-B")]
        self._expect(recs, "outcome")

    def test_inconsistent_outcome_fails(self):
        recs = self.recs("line_a_outage")
        for r in recs:
            if r["kind"] == "outcome" and r["line"] == "LINE-A":
                r["cutoff_met"] = True
        self._expect(recs, "outcome")

    def test_ready_time_without_staged_evidence_fails(self):
        recs = self.recs("line_a_repair")
        for r in recs:
            if r["kind"] == "outcome" and r["line"] == "LINE-A":
                r["evidence_ids"] = ["E1530-cutoff-OUT-0920"]
        self._expect(recs, "staged")

    def test_customer_delivery_claim_fails(self):
        recs = self.recs("normal")
        for r in recs:
            if r["kind"] == "outcome":
                r["customer_delivery"] = "delivered"
        self._expect(recs, "customer_delivery")

    def test_wrong_schema_version_fails(self):
        recs = self.recs("normal")
        recs[1]["trace_schema_version"] = "0.0.0"
        self._expect(recs, "trace_schema_version")

    def test_garbage_and_duplicate_keys_fail(self):
        self.assertNotEqual(st.validate_text(""), [])
        self.assertNotEqual(st.validate_text("not json\n"), [])
        line = self.text("normal").splitlines()[0]
        dup = line[:-1] + ',"seq":0}\n'
        self.assertNotEqual(st.validate_text(dup), [])


class TestSensitiveData(_Base):
    SECRETS = ("someone@example.com", "api_key=abcd1234", "Bearer abcdefghijklmnop",
               "sk-ABCDEFGHIJKLMNOPQRSTUV", "/home/hermes/.env")

    def test_real_traces_have_no_sensitive_strings(self):
        for p in S1:
            text = self.text(p)
            for needle in ("@", "/home/", ".env", "Bearer", "password", "token"):
                self.assertNotIn(needle, text, f"{p} contains {needle!r}")

    def test_validator_rejects_sensitive_values(self):
        for secret in self.SECRETS:
            with self.subTest(secret=secret):
                recs = self.recs("normal")
                recs[2]["payload"]["note"] = secret
                self._expect_sensitive(recs)

    def test_validator_rejects_sensitive_keys(self):
        recs = self.recs("normal")
        recs[2]["payload"]["password"] = "x"
        self._expect_sensitive(recs)

    def _expect_sensitive(self, recs):
        problems = st.validate_text(_reseal(recs))
        self.assertTrue(any("sensitive" in p for p in problems), problems)

    def test_replay_error_is_controlled_fail(self):
        boom = ValueError("fixture broke for someone@example.com api_key=abcd1234 at /home/hermes/x")
        with mock.patch.object(st.sw, "replay", side_effect=boom):
            recs = st.build_records("line_a_repair")
        text = st.serialize(recs)
        self.assertEqual(st.validate_text(text), [])
        recs = _lines(text)
        self.assertEqual(recs[-1]["status"], "fail")
        errs = [r for r in recs if r["kind"] == "error"]
        self.assertEqual(len(errs), 1)
        self.assertEqual(errs[0]["error_type"], "ValueError")
        self.assertEqual(errs[0]["message"], st.ERROR_MESSAGE)
        for needle in ("@", "abcd1234", "/home/"):
            self.assertNotIn(needle, text)
        self.assertFalse([r for r in recs if r["kind"] in ("outcome", "event")])

    # Free-form personal text matches no secret pattern, so redaction cannot catch it.
    PERSONAL = "Priya said Jing is leaving after the review because her mother is ill"

    def test_replay_error_never_records_exception_text(self):
        for exc in (ValueError(self.PERSONAL), KeyError(self.PERSONAL), RuntimeError(self.PERSONAL)):
            with self.subTest(exc=type(exc).__name__):
                with mock.patch.object(st.sw, "replay", side_effect=exc):
                    text = st.serialize(st.build_records("normal"))
                self.assertEqual(st.validate_text(text), [])
                err = next(r for r in _lines(text) if r["kind"] == "error")
                self.assertEqual(err["message"], st.ERROR_MESSAGE)
                self.assertEqual(err["error_type"], type(exc).__name__)
                for word in ("Priya", "Jing", "mother", "leaving"):
                    self.assertNotIn(word, text)

    def test_replay_error_type_is_allowlisted(self):
        custom = type("PriyaMotherIllNote", (Exception,), {})
        with mock.patch.object(st.sw, "replay", side_effect=custom(self.PERSONAL)):
            text = st.serialize(st.build_records("normal"))
        self.assertEqual(st.validate_text(text), [])
        err = next(r for r in _lines(text) if r["kind"] == "error")
        self.assertIn(err["error_type"], st.ERROR_TYPES)
        self.assertEqual(err["error_type"], "Exception")
        self.assertNotIn("Priya", text)

    def test_validator_rejects_free_text_error(self):
        with mock.patch.object(st.sw, "replay", side_effect=ValueError("x")):
            recs = st.build_records("normal")
        for field, value in (("message", self.PERSONAL), ("error_type", "PriyaMotherIllNote")):
            with self.subTest(field=field):
                forged = [dict(r) for r in recs]
                next(r for r in forged if r["kind"] == "error")[field] = value
                problems = st.validate_text(st.serialize(forged))
                self.assertTrue(any("error" in p for p in problems), problems)

    def test_status_must_match_content(self):
        with mock.patch.object(st.sw, "replay", side_effect=ValueError("x")):
            fail_text = st.serialize(st.build_records("normal"))
        forged_pass = fail_text.replace('"status":"fail"', '"status":"pass"')
        self.assertTrue(any("status" in p for p in st.validate_text(forged_pass)))
        forged_fail = self.text("normal").replace('"status":"pass"', '"status":"fail"')
        self.assertTrue(any("status" in p for p in st.validate_text(forged_fail)))


class TestPayloadAllowlist(_Base):
    """Event payloads may hold only the documented S1 fields (``st.PAYLOAD_FIELDS``)."""
    NOTE = "Remember to call Mia's teacher on Thursday about the school trip"

    def _replay_with_extras(self, path):
        real = sw.replay

        def fake(p):
            r = real(p)
            for e in r["events"]:
                if e["type"] == "line_down":
                    e["payload"]["note"] = self.NOTE
                if e["type"] == "impact_derived":
                    e["payload"]["options"]["maintenance_repair"]["comment"] = self.NOTE
            return r
        with mock.patch.object(st.sw, "replay", side_effect=fake):
            return st.serialize(st.build_records(path))

    def test_emitter_strips_unknown_payload_fields(self):
        text = self._replay_with_extras("line_a_repair")
        self.assertEqual(st.validate_text(text), [])
        for needle in ("Mia", "teacher", '"note"', '"comment"'):
            self.assertNotIn(needle, text)
        self.assertEqual(text, self.text("line_a_repair"))

    def test_validator_rejects_unknown_payload_field(self):
        recs = self.recs("normal")
        recs[2]["payload"]["note"] = self.NOTE
        problems = st.validate_text(_reseal(recs))
        self.assertTrue(any("payload" in p for p in problems), problems)
        self.assertFalse(any("Mia" in p for p in problems), problems)

    def test_validator_rejects_unknown_nested_payload_field(self):
        recs = self.recs("line_a_outage")
        imp = next(r for r in recs if r.get("event_type") == "impact_derived")
        imp["payload"]["options"]["maintenance_repair"]["comment"] = self.NOTE
        problems = st.validate_text(_reseal(recs))
        self.assertTrue(any("payload" in p for p in problems), problems)

    def test_validator_rejects_free_text_in_allowed_field(self):
        recs = self.recs("line_a_outage")
        imp = next(r for r in recs if r.get("event_type") == "impact_derived")
        imp["payload"]["cause"] = self.NOTE
        problems = st.validate_text(_reseal(recs))
        self.assertTrue(any("payload" in p for p in problems), problems)

    def test_validator_rejects_unknown_map_key(self):
        recs = self.recs("line_a_repair")
        appr = next(r for r in recs if r["kind"] == "approval")
        appr["payload"]["commitments"]["Mia school trip"] = "kept"
        problems = st.validate_text(_reseal(recs))
        self.assertTrue(any("payload" in p for p in problems), problems)


class TestWriteAndCli(_Base):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = st.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_write_then_validate(self):
        f = self.dir / "repair.jsonl"
        digest = st.write_trace("line_a_repair", f)
        self.assertEqual(f.read_text(encoding="utf-8"), self.text("line_a_repair"))
        self.assertEqual(json.loads(f.read_text().splitlines()[-1])["content_sha256"], digest)

    def test_no_overwrite_by_default(self):
        f = self.dir / "t.jsonl"
        f.write_text("keep me")
        with self.assertRaises(FileExistsError):
            st.write_trace("normal", f)
        self.assertEqual(f.read_text(), "keep me")
        st.write_trace("normal", f, overwrite=True)
        self.assertEqual(f.read_text(), self.text("normal"))

    def test_nothing_written_when_validation_fails(self):
        f = self.dir / "bad.jsonl"
        with mock.patch.object(st, "validate_text", return_value=["forced problem"]):
            with self.assertRaises(ValueError):
                st.write_trace("normal", f)
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_cli_emit_and_validate_all_three(self):
        files = []
        for p in S1:
            f = self.dir / f"{p}.jsonl"
            code, out, _ = self.run_cli("emit", p, "--out", str(f))
            self.assertEqual(code, 0)
            self.assertIn(p, out)
            files.append(str(f))
        code, out, _ = self.run_cli("validate", *files)
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual([r["valid"] for r in report], [True] * 3)
        self.assertEqual([r["status"] for r in report], ["pass"] * 3)

    def test_cli_requires_out_and_refuses_existing(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            st.main(["emit", "normal"])
        f = self.dir / "x.jsonl"
        f.write_text("old")
        code, _, err = self.run_cli("emit", "normal", "--out", str(f))
        self.assertEqual(code, 2)
        self.assertIn("exists", err)
        self.assertEqual(f.read_text(), "old")
        code, _, _ = self.run_cli("emit", "normal", "--out", str(f), "--overwrite")
        self.assertEqual(code, 0)

    def test_cli_rejects_non_local_and_non_s1(self):
        code, _, _ = self.run_cli("emit", "normal", "--out", "https://example.invalid/t.jsonl")
        self.assertEqual(code, 2)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            st.main(["emit", "tier2_wait", "--out", str(self.dir / "t.jsonl")])
        self.assertEqual(list(self.dir.iterdir()), [])

    def test_cli_validate_reports_tampering(self):
        f = self.dir / "t.jsonl"
        f.write_text(self.text("normal").replace('"cutoff_met":true', '"cutoff_met":false', 1))
        code, out, _ = self.run_cli("validate", str(f))
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out)[0]["valid"])


if __name__ == "__main__":
    unittest.main()

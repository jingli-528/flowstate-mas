# flowstate-mas

**FlowState** is a multi-agent line-down recovery system for automotive Tier-1 supplier plants. When an inbound part is late or a machine goes down, it traces the impact, generates recovery options, verifies them with a constraint solver, costs them against freight and OEM contract terms, and hands the plant materials manager a ranked plan to approve and execute.

Built as a project for Mahesh Yadav's AI PM course (Maven).

- [PRD.md](PRD.md): product requirements document (v1.0, Weeks 1–5)
- [docs/evals/](docs/evals/README.md): first eval pack for expert review: 30 HHH questions across end-to-end, per-agent and handoff layers, a 16-case golden set on the virtual plant, local evaluator specs and an expert review guide (D-023, D-024)
- [PROJECT-PLAN.md](PROJECT-PLAN.md): MVP build plan, one sequential track (draft)
- [docs/decision-log.md](docs/decision-log.md): product decisions, alternatives and revision history
- [docs/self-evaluation.md](docs/self-evaluation.md): idea and PRD checklist results
- [docs/virtual-plant.md](docs/virtual-plant.md): virtual plant v0.1 review slice (fixture [plant/virtual-plant.json](plant/virtual-plant.json), checks in [plant/tests/](plant/tests/), offline architecture map [docs/virtual-plant.html](docs/virtual-plant.html)); proposed in D-013
- [docs/review-storyboard.html](docs/review-storyboard.html): static, offline demo storyboard ("Meet the plant", live view, agent swimlane, gated follow-on cases S3/S4 from [plant/review-cases.json](plant/review-cases.json)); a UX preview, not a simulation; proposed in D-014

## Shared-world browser preview (step 2a, loopback only)

Open `http://127.0.0.1:8765/` after starting the local server. The stdlib preview uses one synthetic 08:00–17:00 demo window and one replay clock for both lines, inbound loads, the Tier 2 hold and the sister plant commitment. It starts frozen on the normal path. Choose an injection and response, then start the run. Pause, resume, reset and speed controls operate the replay. The browser gets a point-in-time snapshot and cursor-ordered events over SSE at `/api/world/stream`.

```sh
python3 -B -m plant.line_a_server
python3 -B -m plant.shared_world all --summary
python3 -B -m unittest discover -s plant/tests
```

The server accepts loopback addresses only. Simulation controls have no plant write path. The S1 trace emitter is described below; the eval and agent gates remain in the project plan.

**Deployment status.** The private VPS runs merge commit `d877208`: the shared world at `/` plus the old standalone routes (`/line-a`, `/tier2` and their APIs). The cleanup described below (*D-022*) is in this branch only and is **not deployed**; deploying it needs Jing's separate approval.

The shared world is the only runnable simulation in the current tree (decision *D-022*). The standalone Line A (S1) and Tier 2 (T2) replays, their CLIs and browser views were removed; they remain in git history. Old bookmarks to `/line-a`, `/index.html` and `/tier2` redirect to `/`, and their old API paths (`/api/state`, `/api/meta`, `/api/stream`, `/api/control`, `/api/tier2`) return 404. The historical fixtures [plant/virtual-plant.json](plant/virtual-plant.json), [plant/review-cases.json](plant/review-cases.json) and [plant/tier2-supplier-hold.json](plant/tier2-supplier-hold.json) remain, as do the virtual-plant and review-case model tests; the shared-world tests check that the virtual-plant and Tier 2 fixtures stay unchanged. The launch module keeps its historical name, `plant.line_a_server`, so existing launch commands still work. Nothing here changes the `d877208` deployment.

The step 1 (S1) and Tier 2 gates are checked against the shared-world outcomes below, with the determinism and no-leak standards in [PROJECT-PLAN.md](PROJECT-PLAN.md) §4g. The standalone S1 and T2 numbers (plan §4e, §4f) are kept as historical reference only.

Line A builds 120 premium modules on `WO-A-001` for `OUT-0920`. Line B uses independent base kits and, on every path, completes all 90 modules on `WO-B-001` at 11:30 and stages `OUT-0944` at 11:50 for its 12:00 cutoff.

| Path | Line A stopped (min) | Outbound ready | 15:30 cutoff | Units unfinished at 17:00 |
|---|---:|---|---|---:|
| Normal | 0 | 15:20 | Met | 0 |
| Line A equipment fault | 300 | — | Missed | 90 |
| Line A fault, scripted maintenance repair | 45 | 16:05 | Missed (8 not built at 15:30) | 0 |
| Primary trailer delay | 45 | 16:05 | Missed | 0 |
| Tier 2 hold, wait | 270 | — | Missed | 75 |
| Tier 2 hold, regular | 90 | 16:50 | Missed | 0 |
| Tier 2 hold, express | 0 | 15:20 | Met | 0 |
| Tier 2 hold, sister spare | 210 | — | Missed | 45 |

**Line A recovery (`line_a_repair`; UI: injection "Line A equipment fault", response "Line A maintenance repair").** This path has the same start and the same 12:00 fault as the no-action path, and the two are identical until 12:10. At 12:00 both show a decision-time repair option that assumes approval at 12:00: resume 12:35, outbound ready 15:55, 3 modules not built by cutoff. At 12:10 a separate scripted approval (simulation only) books the repair. The repair durations are an explicitly synthetic assumption: 25 min to swap the controller for a stores spare, then 10 min of first-off verification. Line A resumes at 12:45 and must still build 90 modules at 30/h. It completes at 15:45 and the outbound is ready at 16:05. That misses the 15:30 cutoff with 112 of 120 built, so 8 are short at cutoff. No action leaves 90 short.

The recovery happens on Line A itself. It adds no stock, crew, capacity or Line B resource and changes no work order, outbound load or commitment. Line B finished before the fault, and its 12:00 commitment is unaffected. The replay models outbound readiness and the cutoff only, not loading, departure or customer delivery. A no-stop recovery was not modelled: Line A must resume by 12:10 to meet 15:30, only 10 minutes after the fault, and a repair that fast after a separate approval is not believable.

The 09:10 Tier 2 notice identifies its motor lot. The 09:45 Tier 1 confirmation links that lot to the inbound load and reveals a 75-part shortage with no-action run-out at 12:30. Response forecasts assume approval at 09:45. When the scripted express approval executes at 10:00, its usable-parts forecast is 12:10, compared with 11:55 in the decision-time table. The express deadlines are 10:20 to avoid a stop and 10:30 to meet cutoff. The sister shuttle moves 30 spare parts and preserves the donor's 40-part commitment.

## S1 local traces (step 2, S1 only)

On 2026-12-14 Jing accepted the S1 replay (`normal`, `line_a_outage`, `line_a_repair`) and authorized the **trace system only**. That approval does not cover evals, S2, deployment, a UI or a trace viewer, or any export. `plant/s1_trace.py` (stdlib only) wraps the actual shared-world replay results and changes neither the simulation nor the server.

```sh
mkdir -p traces   # gitignored
python3 -B -m plant.s1_trace emit line_a_repair --out traces/line_a_repair.jsonl   # refuses to overwrite; --overwrite to replace
python3 -B -m plant.s1_trace validate traces/*.jsonl                               # JSON report; exit 1 if any trace is invalid
python3 -B -m unittest plant.tests.test_s1_trace -v
```

- **One local JSONL file per run.** Every line is a canonical JSON record carrying `trace_schema_version` (`s1-trace/0.1.0`), `trace_id`, `run_id`, `scenario_id` (`S1`), `seq`, `span_id` and `parent_span_id`. `run_start` records the fixture's SHA-256 and the code version: SHA-256 hashes of `shared_world.py` and the emitter. The trace contains no wall-clock time, and every ID is derived from these inputs, so repeat runs are byte-identical. `run_end` holds the SHA-256 of every line before it. These hashes are **integrity checks, not authentication**: they catch accidental or naive edits and pin versions, but anyone who edits a trace can recompute them.
- **`pass` means captured, not cutoff met.** `run_end.status` is `pass` when the replay ran and was traced completely, and `fail` only when the replay raised an error. Whether a line met its dock cutoff is in its `outcome.cutoff_met`: `line_a_outage` and `line_a_repair` both pass while Line A misses 15:30.
- **Records.** Each replay event becomes an `event` record with its source, `event_time` and `available_at` (in the shared world both equal the event's `t`), its payload and its evidence IDs. A payload holds only the documented S1 fields for its event type (`PAYLOAD_FIELDS` in `plant/s1_trace.py`); the emitter strips any other field before writing. Evidence must refer to earlier, already-available events. The scripted 12:10 approval is an `approval` record (`SCRIPTED_APPROVER`, `scripted`, `simulation_only`, citing the 12:00 impact). It is linked to a `simulated_action` for `MWO-A-0001` whose effect is the 12:45 `line_up`, with `real_write: false`. There is one `outcome` per line: outbound readiness against the dock cutoff, with `customer_delivery: "not_modelled"`. There are explicit `skip` records for the solver, tools and agent, which do not exist yet. A replay exception becomes a `fail` trace with an `error` record that holds a fixed generic message and an allowlisted error type (a built-in type name, otherwise `Exception`); the exception's own text is never recorded.
- **Validation runs before anything is written.** It checks schema and types (unknown fields are rejected, including undocumented payload fields, map keys that are not fixture IDs, and free text in payload values other than the fixture's own `basis` text), the fixed error message and type, seq, span and parent links, time order inside the demo window, `event_time ≤ available_at`, that evidence was available earlier, approval/action linkage, complete traces (both line outcomes, all events, consistent status), the digest, and that no sensitive keys or values appear (e-mail addresses, tokens, keys, local paths, `.env`).

| Run | Line A stop | `OUT-0920` ready | 15:30 cutoff | Short at cutoff | Line B (`OUT-0944`, 12:00) |
|---|---:|---|---|---:|---|
| `normal` | 0 | 15:20 | Met | 0 | ready 11:50, met |
| `line_a_outage` | 300 | — | Missed | 90 | ready 11:50, met |
| `line_a_repair` | 45 | 16:05 | Missed | 8 | ready 11:50, met |

The S1 trace gate is not yet claimed: Jing still needs to review this slice.

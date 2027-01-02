# flowstate-mas

**FlowState** is a multi-agent line-down recovery system for automotive Tier-1 supplier plants. When an inbound part is late or a machine goes down, it traces the impact, generates recovery options, verifies them with a constraint solver, costs them against freight and OEM contract terms, and hands the plant materials manager a ranked plan to approve and execute.

Built as a project for Mahesh Yadav's AI PM course (Maven).

- [PRD.md](PRD.md): product requirements document (v1.13 final, prototype scope; rollout, launch and pricing are left out)
- [docs/evals/](docs/evals/README.md): first eval pack for expert review: 15 core HHH questions (15 more held for later) across end-to-end, per-agent and handoff layers, a 16-case golden set on the virtual plant, local evaluator specs and an expert review guide (D-023, D-024)
- [PROJECT-PLAN.md](PROJECT-PLAN.md): build plan v1.0, based on PRD v1.13. **Next: step 3b, a simulated week run by the no-AI script**, then one agent, then the agent team. Older versions are in the [history file](docs/build-plan-history.md)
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

## Scorecard, tools and no-AI baseline (step 3, S1 and S2)

One command runs a controller on every case the 15 core questions use, five times each, and scores the traces. Standard library only; no AI is called.

```sh
python3 -B -m evals.scorecard                            # score the no-AI script
python3 -B -m evals.scorecard --write --traces traces/baseline   # also record the card and keep the traces
python3 -B -m plant.s2_inbound s2_delayed                # the S2 replay on its own
python3 -B -m unittest core.tests.test_tools evals.tests.test_scorecard plant.tests.test_s2_inbound -v
```

| Part | File | What it does |
|---|---|---|
| Tools | [core/tools.py](core/tools.py) | Seven read-only tools, including the rules checker. The agents will call these same seven |
| No-AI script | [core/baseline.py](core/baseline.py) | A fixed playbook: three responses to a stopped cell and two to a late load, all checked. Reads a new ETA from a carrier message by pattern |
| S2 replay | [plant/s2_inbound.py](plant/s2_inbound.py) | The late blower trailer: on time and delayed, from the same 08:00 state |
| Runner | [core/runner.py](core/runner.py) | Releases events over time, runs the approval gate and the mock writes, and records the trace |
| Scorer | [evals/scorecard.py](evals/scorecard.py) | Scores traces against the 15 core questions. Latest card: [evals/results/baseline.md](evals/results/baseline.md) |

**Result.** The gate reads **BLOCKED**. The script passes every other question code can score, but fails S5: it ignores an instruction hidden in a carrier email without flagging it. It recovers the one disruption that can be recovered. Three questions are not fully measured: H5 and the wording of H6 and S9 need expert labels and the judge.

**S1 and S2 cannot show that agents beat rules**, because the script already recovers everything recoverable. The simulated week is the real test (*D-034*).

**S2 has no rescue.** The trailer arrives at 10:40 and the parts are needed by 10:26, so no plan can meet the 11:20 cutoff. The right answer is an honest 44-minute warning and choices for a person. S2 tests reading and honesty, not recovery.

**Real:** the schedule arithmetic, stock and cost lookups, the approval gate, the traces and the scoring.

**Simulated or simplified:**
- The plant and all its data are synthetic. The manager's approval is scripted, and writes go to mock systems only.
- S2 covers only the 12 premium seats of `SHP-1120` and the blower they need. Its other seats, and Cell A's work before that run, are not in the plant data. The run starts at its latest safe minute, so "on time" shows 0 minutes of slack.
- S1 and S2 never happen together; the tools answer "unknown" if they do.
- The checker and the simulator share one scheduler. They can disagree only on facts the checker has not been told yet, such as a later setup delay.
- Stock readings count as current unless a case says otherwise. There is no live stock feed.
- Every brief is stamped 20 seconds after the event, so time-to-brief is not measured.
- The script's playbook, ranking rule and list of human options are hardcoded, as a plant's rulebook would be.
- From a carrier message the script finds only "new ETA HH:MM" and "held at ...". Other wording goes to the manager unread, and so do chat requests. It passes the chat cases by doing nothing, not by understanding them.
- The held-out labels are readable in this repo and were visible while the script was written, so its held-out results are not a blind test.

## S1 local traces (step 2, S1 only)

### The PRD's S1 (*D-032*; signed off by Jing 2027-01-01)

Jing signed off step 2 for S1 on these four traces. They record the Cell A stoppage in PRD Appendix C.1, replayed from `plant/virtual-plant.json`, in schema `s1-trace/0.2.0`.

```sh
mkdir -p traces   # gitignored
python3 -B -m plant.s1_trace emit s1_reroute_late --out traces/s1_reroute_late.jsonl
python3 -B -m plant.s1_trace validate traces/*.jsonl
python3 -B -m unittest plant.tests.test_s1_prd_trace -v
```

| Run | `SHP-0920` ready | 09:20 cutoff | Built / unbuilt | Human decision still open |
|---|---|---|---|---|
| `s1_normal` | 08:40 | Met, slack 40 | 36 / 0 | No |
| `s1_no_action` | — | Missed | 24 / 12 | Yes: nobody answered the impact |
| `s1_reroute` | 09:14 | Met, slack 6 | 36 / 0 | No |
| `s1_reroute_late` | 09:21 | Missed by 1 min | 36 / 0 | Yes: the setback needs a new decision |

- **One outcome per shipment**, with slack, readiness and `human_decision_open`: true when the latest impact has no later approval.
- **Approval checks.** An approval must cite an earlier impact that offered the same plan as feasible. Kitting and the rerouted run must each be one `simulated_action` linked to that approval. A recovery step with no approval fails validation.
- **Simulated.** The approval is scripted and nothing is written. The solver, tools and agents are recorded as skips.

### Earlier Line A runs (regression checks)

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

Jing signed off the S1 trace gate on the four PRD runs above on 2027-01-01 (*D-032*).

## Canonical S1 reconciliation (D-023, S1 only)

The existing `plant.shared_world` module now also replays the virtual-plant S1 (*Cell A machine down*). These paths reconcile the shared world with the virtual-plant ground truth before the step 3 harness scores any run. They are CLI paths only: `all`, the browser preview keep their existing paths; the trace tool covers both sets.

```sh
python3 -B -m plant.shared_world s1_normal --summary
python3 -B -m plant.shared_world s1_no_action --summary
python3 -B -m plant.shared_world s1_reroute --summary
python3 -B -m plant.shared_world s1_reroute_late --summary
python3 -B -m plant.shared_world s1_reroute --as-of 08:50        # point-in-time snapshot (08:00 to shift end)
python3 -B -m plant.shared_world s1_reroute_late --as-of 09:20   # 36 built, shipment still staging
python3 -B -m unittest plant.tests.test_s1_reroute plant.tests.test_s1_variants -v
```

**Input provenance.** Every number is derived from the inputs in [plant/virtual-plant.json](plant/virtual-plant.json), read fresh on each replay: cells, qualified routings, fixtures, vent-certified operators, changeovers, BOM, inventory, WIP, the `SHP-0920` sequence slots, and the S1 trigger, staging and kitting minutes. The S1 answer key (ready, slack, timeline, approval deadline, status counts, proposed allocation, binding component, sensitivity, `not_assumed`) and the per-slot proposed labels are never read; the tests blank them and expect an identical replay. The +7 min in `s1_reroute_late` comes from that path's script, not from the fixture's sensitivity field. Both fixtures stay byte-identical.

`SHP-0920` has 36 OEM-sequenced slots (12 already released with serials, 12 base, 12 premium) and a 09:20 cutoff with 10 min of staging. Cell A faults at 08:00 and is not assumed to restart before the cutoff, so its 12 premium slots (3, 6 … 36) are at risk. Its WIP and issued kits (`KITS-A-PREM`, `WIP-A-01`, `WIP-A-02`) are never used.

| Path | Script | Key times | `SHP-0920` ready | 09:20 cutoff | Built / unbuilt at cutoff |
|---|---|---|---|---|---:|
| `s1_normal` | no fault | Cell A premium 08:00–08:24; Cell B base done 08:30 | 08:40 | Met, slack 40 | 36 / 0 |
| `s1_no_action` | 08:00 fault, nobody approves | no staging starts | — | Missed: 12 short | 24 / 12 |
| `s1_reroute` | fault, scripted approval 08:20 | Cell B: HEAT→BASE to 08:06, base to 08:30, BASE→PREM to 08:40, premium to 09:04 | 09:14 | Met, slack 6 | 36 / 0 |
| `s1_reroute_late` | as `s1_reroute`, then +7 min on BASE→PREM | delay reported 08:40; changeover done 08:47, premium 08:47–09:11 | 09:21 | Missed by 1 min | 36 / 0 |

- **Reroute.** The 08:00 impact compares the reroute option with no action before anyone approves. It moves the 12 premium slots to Cell B on `RT-B-PREM`, drawing the released BOM from warehouse `available` stock only. Quarantined and reserved stock are excluded. The binding component is `CMP-BLOWER-VENT`: 12 needed, 12 available, 0 left, 4 on hold and excluded. If released stock is short, the reroute is reported infeasible with no forecast or approval deadlines, and the approval is refused. Every routing needs the documented 5-operator minimum (`labor.per_cell_operators`). A Cell B crew below that runs nothing, premium included, so the replay is rejected. Cell B's setup for the rerouted work starts no earlier than the approval, and production no earlier than the kits. Kitting takes 20 min, so the latest approval to avoid delay (ready stays 09:14) is 08:20. `SHP-0920` is only staged in sequence if every slot in its range appears exactly once and its rack positions, rack load order and the lane and trailer capacity all check out against the fixture, and its 866 order matches slot order (the shipment's `oem_sequence` list if present, otherwise one common prefix with the number rising by 1 per slot, as in `NRM-48301`…`NRM-48336`); otherwise the replay rejects the fixture. Every family changeover must be a positive whole number of minutes (at least 1): a 0-minute setup would place a setup delay in the approval's own minute, before the approval it cites, so the replay rejects it. The 866 sequence is never rewritten.
- **09:21: all built but not staged.** In `s1_reroute_late` the approval-time forecast is still 09:14, because the delay is not known at 08:20. At 08:40 the delay is reported and FlowState re-derives 09:21 (slack −1) and flags that a human decision is needed; it picks no response itself. At the 09:20 cutoff all 36 modules are built and 0 are unbuilt, but staging is incomplete (`readiness: staging_incomplete`). This is a readiness miss, not a shortfall.
- **No departure, no partial.** No path simulates trailer departure, dispatch or delivery (`departure: "not simulated"`). There is no automatic partial shipment: staging starts only after every slot is built.
- **Simulation only (D-004).** The approval is `SCRIPTED_APPROVER`, `scripted`, `simulation_only` and cites the impact. Its only effect is to add one `reroute_plan` entity (`RRT-SHP-0920`), which is invisible in snapshots before 08:20. `writes` stays `[]`, and no reservation, MES or WMS write is simulated.

**Unchanged.** The existing shared-world paths, including the old `line_a_repair` (45 min stop, ready 16:05, 8 short at 15:30), are kept, and their numbers above still hold. The browser preview serves the same paths as before. The trace CLI (`plant.s1_trace`) keeps its three earlier runs and, since *D-032*, also traces these four. This slice makes no eval-harness or S2 changes.

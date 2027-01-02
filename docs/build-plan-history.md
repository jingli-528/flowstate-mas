# FlowState build plan: history

**Not current.** The build plan is [PROJECT-PLAN.md](../PROJECT-PLAN.md). This file keeps text removed when the plan was rewritten for PRD v1.13 on 2027-01-01 (v1.0, *D-034*). The wording is unchanged; only file links were adjusted for this folder. Section numbers, statuses and "current" refer to the version named in each heading, and git history holds every full version.

## Header and version notes, v0.3 to v0.14

**Version:** v0.14 draft · **Date:** 2027-01-01 (v0.13: 2027-01-01, v0.12: 2026-12-31, v0.11: 2026-12-14, v0.10: 2026-12-13, v0.9: 2026-12-13, v0.8: 2026-12-13, v0.7: 2026-12-12, v0.6: 2026-12-12, v0.5: 2026-12-12, v0.4: 2026-12-12, v0.3: 2026-12-05, v0.2: 2026-12-05, v0.1: 2026-11-30) · **Based on:** [PRD.md](../PRD.md) v0.3 (original baseline), plus the v1.1 WK addendum (now PRD v1.9 Appendix C.2)
**Status:** Draft. v0.3 replaced the two-track split with one sequential track (*D-015*, which supersedes *D-011*). v0.4 (*D-016*) records Jing's review outcome and adds a mandatory trace-system step and the eval approach. v0.5 (*D-017*, proposed) adds an explicit typed-tool substep (step 3a) before the first LLM agent, fixes how the knowledge graph sits behind tools in step 6, and plans MCP as an optional later transport adapter. v0.6 (*D-018*, proposed) plans **one demo web app with four views** (Operations, MAS, Raw trace explorer, Eval Results), stages each view behind an existing step, and plans private hosting on the **existing Hostinger VPS** (Section 4d). v0.7 (*D-019*, proposed) specifies the **first private browser review** (step 2a, Section 4e): a replay-driven, genuinely streaming simulated UNS feed and a default operations dashboard, placed after a minimal event/trace contract and before the full trace system, evals and MAS. v0.8 (*D-020*, accepted) adds an **independent, synthetic Tier 2 supplier-lot hold scenario** (`T2_supplier_hold`, Section 4f) as a **cross-company comparison gate** that must be run before the MAS (step 5) or MAS + graph (step 6) is judged. It is additive: it replaces neither S1 nor S2. Jing explicitly approved the plan and the deterministic Tier 2 simulation. MVP scope, S1/S2, the existing step gates (including the trace and agent gates), contracts, the optional MCP plan and the PRD are unchanged.

**v0.9 status (2026-12-13; historical, superseded by the current status below).** Accepted decision *D-021* makes the shared-world replay the default loopback browser review (Section 4g). The standalone S1 and T2 previews and CLIs serve regression checks. The S1 and T2 implementations are in the local `main` history. The current private VPS release, merge commit `62d580b`, serves the standalone S1 preview at `/` and T2 at `/tier2`. The shared-world preview is built in the current branch and is undeployed. Deployment requires separate approval.

**v0.10 status (2026-12-13).** Accepted decision *D-022* keeps only the shared-world simulation runnable in the current tree. The standalone S1 and T2 replays, their CLIs, browser views, API routes and dedicated runtime tests were removed; they remain in git history. Old page bookmarks (`/line-a`, `/index.html`, `/tier2`) redirect to `/`; the old API paths return 404. The historical fixtures, the virtual-plant and review-case model tests, and the decision history stay. *D-022* supersedes only the part of *D-021* that kept the standalone previews and replays for regression checks. Scope is unchanged. The step 1 (S1) and T2 replay gates are now checked against the shared-world outcomes in Section 4g, under the same determinism and no-leak standards; the standalone numbers in Sections 4e and 4f stay as historical reference. S2, the T2 comparison gate and the trace, eval, tool and agent gates are unchanged.

**v0.14 (2027-01-01, docs only, pending review).** PRD v1.12 moves component, scope, data and market detail into Section 4k, unchanged. No step gate, scenario, number or go-ahead changes.

**v0.13 (2027-01-01, docs only, pending review).** PRD v1.10 moves the per-agent prompt strategy into Section 4j, unchanged. PRD v1.9 moves the demo requirements and acceptance tests AT-01 to AT-16 into Section 4i, in the v1.8 wording, which covers four S1 paths in AT-13 and adds detail to AT-05; no test or threshold is loosened. The one-week scenario is the prototype's starting design scope (PRD v1.3 onward), so where Section 4h says "follow-on", the PRD governs its timing. No step gate, scenario, number or go-ahead changes.

**v0.12 (2026-12-31, docs only, pending review).** Proposed *D-027* adds Section 4h: one bounded **one-week follow-on (WK)** on the shared world, the chosen ceiling on capstone prototype complexity. It is a design, not a build go-ahead. It changes no step gate, S1, S2, T2 or the golden set, and the *D-023* reconciliation gate still applies before the step 3 harness scores real runs. Since v0.11, the S1 trace system was merged in PR #5 and PRD v1.0 with the first eval pack in PR #6. The status and deployment lines below are historical and are not re-verified here; this update makes no deployment claim.

**v0.11 status (2026-12-14; historical).** Jing **accepted the S1 replay** (`normal`, `line_a_outage`, `line_a_repair`; Section 4g) on 2026-12-14 and authorized the **step 2 trace system only**, for S1. The authorization does not cover evals (step 3), S2, deployment, a UI or trace viewer, or OpenTelemetry or any other export. The S1 trace emitter, validator and CLI (`plant/s1_trace.py`, Section 4a) are implemented in this branch, undeployed, and **pending Jing's review**. The step 2 gate is not claimed until that review. Scope, PRD and every other gate are unchanged.

**Deployment (current).** The private VPS runs merge commit `d877208`: the shared world at `/` plus the old standalone routes (`/line-a`, `/tier2` and their APIs). The *D-022* cleanup is not deployed; deploying it requires Jing's separate approval.

The S1 trace system is signed off. The eval harness, typed tools and scripted baseline are built for S1 and S2 and await review (Sections 4b, 4c). Traces for T2 and agents, plus the agents, MAS, graph, MCP adapter and Agent Zero audit, remain planned. Step gates, including the D-020 cross-company comparison requirement, continue to apply.

## Section 3: build sequence (v0.14)

One track, in order. Each step starts only when the previous gate passes and Jing approves it. Each comparison step changes **one thing** and reuses the same scenarios, initial state, tools, traces and evals.

v0.4 inserts the trace system as step 2, so the later steps move down by one (v0.3 steps 2–6 are now steps 3–7). Their content and gates mean the same as before.

v0.5 adds **step 3a** (typed tool layer, Section 4c) as a substep inside step 3, with **no renumbering**: the S1 eval harness comes first, then step 3a builds and contract-tests the tools, then the scripted baseline runs on those tools and its scorecard closes step 3. Step 3a must pass before the first LLM agent (step 4).

v0.6 adds **no steps and changes no gates**. The demo app's views (Section 4d) are staged behind the existing steps: each view is built only after the step it depends on has produced real output, and each needs its own go-ahead.

v0.7 adds **step 2a** (first private browser review, Section 4e) inside step 2, with **no renumbering and no gate changes**: step 2 first fixes a minimal event/trace contract, step 2a reviews a thin live slice built on it, and the rest of step 2 (the full trace system and its gate) still has to pass before step 3. Step 2a does not open step 3.

v0.8 adds the **T2 comparison scenario** (Section 4f) with **no renumbering and no change to any step gate**. "T2" names the Tier 2 supplier-hold scenario, not step 2. Its replay sits alongside step 1 as a separately approved scenario; it does not open step 2 or any later step. It adds one condition on **judging** results, not on moving between steps: no conclusion that the MAS (step 5) or the knowledge graph (step 6) adds value is drawn until T2 has been run through the same evals by the compared configurations.

| Step | What | Status (2026-12-14) | Gate to the next step |
|---|---|---|---|
| **0** | **Review gate.** Storyboard and virtual plant reviewed by Jing, plus an explicit go-ahead for simulation work. | **Done, with limited scope.** Jing explicitly approved the storyboard and the virtual plant, then authorized **Line A (S1, Cell A down) simulation only** (*D-016*). This does **not** authorize the S2 replay, agents, the MAS or any later step. Each needs its own go-ahead. | — |
| **1** | **Replayable simulation.** Deterministic replay of the 2-cell, 3-SKU plant from the normal 08:00 state (Section 4): mock MES/WMS/QMS/CMMS/TMS/EDI, the approval-gated write path, and the record types in Section 5. Outside-plant ETA records (TMS) and customer order records (EDI 862/866 version, shipment, ASN) use **shared IDs from the simulator's initial feeds onward**. **Trace hooks are designed while the replay is built** (Section 4a), so step 2 doesn't need a rewrite. | **S1: CLI was implemented, tested and merged to `main`; *D-022* removed it from the current tree (git history keeps it).** The shared-world replay (Section 4g) is the runnable simulation. **S2 built (2027-01-01), pending Jing's review:** `plant/s2_inbound.py` reproduces the S2 numbers. | **S1 gate (checked against the shared world, Section 4g "Gate checks"):** the no-fault (`normal`), no-action (`line_a_outage`) and recovery runs replay identically from the same 08:00 state; deterministic code reproduces their Section 4g rows; and no view shows a fact before its time. Jing authorized a scripted Line A recovery run, `line_a_repair` (Section 4g). It is merged to `main` and undeployed. **Jing accepted the S1 replay on 2026-12-14**, which opens step 2 for S1 only. The standalone S1 numbers (Section 4e, virtual-plant §6a) are historical reference only. This gate alone opens step 2 for S1. **S2 gate (MVP requirement, separately authorized, not blocking):** deterministic code reproduces the S2 numbers. AT-12 to AT-16 pass once both are done. |
| **2** | **S1 signed off by Jing (2027-01-01, *D-032*): the trace tool covers the PRD's four S1 paths, on `claude/s1-canonical-traces`. Hermes: do not continue `hermes/reconciled-s1-traces`.** **Trace system (mandatory).** Every replay, baseline, agent and MAS run writes a versioned local JSONL trace (Section 4a). Later steps are scored from these traces. S1 first; S2 is added when its replay exists. | **S1: emitter, validator and CLI implemented in this branch (`plant/s1_trace.py`, Section 4a), pending Jing's review; undeployed.** Authorized 2026-12-14 for the S1 trace system only. Traces for S2, T2, the baseline, agents and the MAS, plus evals, UI and export, are not built and each needs its own go-ahead. | Replays of the S1 step 1 runs produce complete, schema-valid traces; traces from repeat runs match apart from wall-clock fields; a run with a missing required field or an unlinked write fails trace validation. |
| **2a** | **First private browser review (new in v0.7).** After the minimal event/trace contract (run ID, UNS envelope, event and available-at times, ordered cursor) and before the full trace system, trace explorer, evals and MAS: a replay-driven simulated UNS stream over SSE and the default operations dashboard (Section 4e). | Shared-world preview at `/` (Section 4g). Deployed privately in `d877208` alongside the old `/line-a` and `/tier2` routes. In this branch *D-022* retires the standalone S1 preview (`/line-a` redirects to `/`); that cleanup is undeployed. |  Jing reviews the slice against the Section 4e checks. Passing it **does not** satisfy the step 2 gate or open step 3. |
| **T2** | **Tier 2 supplier-lot hold comparison scenario (new in v0.8).** Independent, synthetic, deterministic replay of a cross-company case (Section 4f): a Tier 2 lot hold, a Tier 1 lot confirmation, and two plants' commitments. Plus a point-in-time browser review at `/tier2`. Not S1, not S2, not a replacement for either. | The standalone replay, CLI, tests and `/tier2` were retired by *D-022* (git history keeps them); the fixture remains. The shared-world Tier 2 paths are the browser review (deployed in `d877208`; the *D-022* cleanup is undeployed). | **Replay gate (checked against the shared world, Section 4g "Gate checks"):** the four Tier 2 responses (`tier2_wait`, `tier2_regular`, `tier2_express`, `tier2_sister`) replay identically; deterministic code reproduces their Section 4g rows, decision-time options and deadlines; and no view leaks a fact before its time, checked every minute on every path. The four standalone outcomes in Section 4f are historical reference only. **Comparison gate:** T2 is run through the same evals as S1, by every configuration being compared, before the step 5 or step 6 results are judged. Opens no step. |
| **3** | **Eval harness and scripted no-agent baseline.** One command scores every scenario from its traces (Section 4b). The baseline is a fixed script that calls the same tools (the step 3a typed tools: impact rules, solver, optional costing) with no LLM, and reuses the shared IDs from step 1. S1 first. | **S1 and S2 built (2027-01-01), pending Jing's review:** `evals/scorecard.py`, `core/baseline.py`, [scorecard](../evals/results/baseline.md). | Baseline scorecard recorded for S1; S2 is added once the S2 replay and its traces exist. |
| **3a** | **Typed tool layer (substep of step 3, new in v0.5).** After the S1 trace and eval foundations, and before the first LLM agent: define and build a minimal set of typed, read-only tools as **normal Python functions** for the no-agent baseline, with a draft catalog mapping each agent role to its tools (Section 4c). Each tool passes **contract tests before any caller is enabled**. | **S1 and S2 built (2027-01-01), pending Jing's review:** seven tools in `core/tools.py`; contract tests pass. | Every catalog tool passes its contract tests on the S1 fixtures (schema, as-of filtering, missing/unknown handling, trace IDs and evidence, freshness, read-only and side-effect-free); the scripted baseline runs only through these tools. |
| **4** | **One agent.** A single LLM agent with the same tools (step 3a), called directly as Python functions. | Planned. | Same evals run; results compared with the baseline. |
| **5** | **Minimal multi-agent system (MAS).** Intake → impact → planner → solver → commercial → orchestrator → human approval → execution (*D-008*), with the runtime orchestrator owning the incident. Workers use the same step 3a tools. | Planned. | AT-01 to AT-08 pass; compared with step 4. |
| **6** | **MAS + knowledge graph.** The only change is a graph over the same records and shared IDs, used as a **backend behind bounded read-only tools**, not as a tool or an agent itself (Section 4c). | Planned. | Incremental comparison with step 5 on the same evals; graph-backed tools pass the same contract tests as their step 3a versions. |
| **WK** | **One-week capstone follow-on (scope limit accepted, *D-027*; not built).** The shared world over 7 calendar days, with one policy-controlled part, comparing the baseline, one agent and the MAS (Section 4h). | Not built. Each piece needs Jing's go-ahead, not before step 3a tools and the solver exist. | No gate. It opens or blocks no step and is never a precondition for S1 or S2. |
| **7** | **Agent Zero.** First an **isolated audit** (sandbox, synthetic data only, no secrets, no repo write access, no network writes). Then, optionally, the same-eval comparison. If compatible, this isolated external-client trial is where an optional MCP adapter over the read-only tools would first be tried (Section 4c). | Planned. | Audit findings reviewed by Jing. It enters the demo path only through a new decision. |

**Fixed in every step:** the solver decides feasibility, not the LLM (*D-004*). A person approves every write. External messages are drafts only. There are no PLC or equipment commands. From step 2 on, every run writes a trace. From step 3a on, the scripted baseline, the single agent and the MAS use the same tools and the same evals; no agent gets a tool that writes.

**Scenarios and gates (unchanged from *D-014*):** S1 then S2 are the MVP. S3 (delivered lot fails receiving) and S4 (roster double booking) are follow-ons. They're built only after S1 passes AT-01 to AT-07 (step 5 or later; this was "step 4" before the v0.4 renumbering), and they're the first thing dropped if time runs short. The backlog cases (supplier cancellation, OEM-confirmed release revision) are written down only. Every case runs alone on 2 cells and 3 SKUs. The earlier, larger plant-data target (about 30 parts, 2 OEMs, 20+ seeded variants, about 40 messages) is kept as a later eval-set extension. It needs its own review and doesn't change the demo plant.

## Section 4a: trace notes for the Line A runs (v0.11)

**S1 implementation (v0.11; pending Jing's review).** `plant/s1_trace.py` (stdlib only) traces the actual shared-world replay results of `normal`, `line_a_outage` and `line_a_repair`, with no change to the simulation or the server. The CLI is `python3 -B -m plant.s1_trace emit <run> --out FILE` (explicit local path; existing files are never overwritten without `--overwrite`) and `python3 -B -m plant.s1_trace validate FILE...`. Tests are in `plant/tests/test_s1_trace.py`. Implementation choices, recorded here for review (they are not product decisions):
- **Schema `s1-trace/0.1.0`.** The record kinds are `run_start`, `event`, `approval`, `simulated_action`, `outcome`, `skip`, `error` and `run_end`. Field lists are fixed and unknown fields fail validation.
- **Times.** A shared-world event carries one time `t`, when the fact becomes visible (Section 4g), so every event record has `event_time == available_at == t`. The validator still enforces `event_time ≤ available_at` and non-decreasing `available_at` in `seq` order.
- **Versions and reproducibility.** The code version is the SHA-256 of `shared_world.py` and of the emitter; no git commit is recorded, so uncommitted edits still change it. The trace holds no wall-clock time at all, so repeat runs are byte-identical, not just equal apart from wall-clock fields. `run_end.content_sha256` covers every earlier line. The SHA-256 values are integrity checks, not authentication: they catch accidental or naive edits and pin versions, but anyone who edits a trace can recompute them.
- **Status.** `run_end.status` is capture status: `pass` means the replay ran and was traced completely; `fail` means the replay raised an error. It is not a cutoff result. `line_a_outage` and `line_a_repair` pass while Line A misses 15:30; the cutoff result is in each line's `outcome.cutoff_met`.
- **Payloads.** An event payload holds only the documented S1 fields for its event type (`PAYLOAD_FIELDS`). The emitter strips any other field before writing; the validator rejects undocumented fields, map keys that are not fixture IDs or S1 option names, and free text in payload values (only the fixture's own `basis` text is allowed).
- **Approvals and writes.** The scripted 12:10 approval (`SCRIPTED_APPROVER`, `scripted`, `simulation_only`, citing the impact) is linked to a `simulated_action` for `MWO-A-0001`, whose effect is the 12:45 `line_up`, with `real_write: false`. `run_end.writes` is 0. An action with no earlier matching approval fails validation.
- **Outcomes.** There is one outcome per line: readiness against the dock cutoff, with `customer_delivery: "not_modelled"`. Each outcome cites its cutoff and staged events.
- **No fabricated phases.** The solver, tools and agent appear only as `skip` records with a reason. They are never counted as passes.
- **Errors.** A replay exception becomes a `fail` trace with an `error` record that holds a fixed generic message and an allowlisted error type (a built-in type name, otherwise `Exception`). The exception's own text is never recorded, because free-form text matches no secret pattern and redaction alone cannot keep it out. The validator enforces both, and rejects sensitive keys or values anywhere in a trace.
- **Validation before output.** A trace is validated in memory, then written atomically. If validation fails, nothing is written.
- **Not built (needs its own go-ahead):** evals, S2/T2 traces, deployment, the raw trace explorer or any UI, and OpenTelemetry or any other export.

**Built alongside the replay.** While the Line A replay is built in step 1, its event records keep the fields a trace needs (event time, available-at time, sequence number, record IDs), so step 2 wraps the replay instead of reworking it. Step 2 itself starts only after step 1's gate passes and Jing approves.

## Section 4e: first private browser review (step 2a, v0.7)

**Purpose.** Let Jing watch the S1 plant run in a browser, privately on the Hostinger VPS, before the full trace system, evals or any agent exist. It is the first build of the Section 4d Operations view, cut to what the replay already produces. Prerequisites: the S1 replay is merged, and the minimal event/trace contract below is fixed.

**Minimal event/trace contract (first part of step 2).** Every streamed message uses the virtual-plant §9 UNS envelope (`event_id`, `idempotency_key`, `producer`, `topic`, `source_ts`, `ingest_ts`, `seq`, `quality`, `schema`, `payload`) plus a `run_id` and a per-run, strictly increasing `cursor`. `source_ts` is the **simulated event time**; `ingest_ts` is the **simulated available-at time**; the cursor follows (`ingest_ts`, `seq`) delivery order. The same records later become trace inputs (Section 4a); this contract does not replace the full trace system.

**Streaming, not staged.**
- A server-side process runs the existing S1 replay on a **replay clock** (adjustable speed) and publishes each event into an in-process **simulated UNS** (topic tree with retained last values) when the clock reaches its `ingest_ts`. No event is sent before its simulated availability.
- The browser receives the feed over **SSE**. It is **not** a static JSON file loaded whole and **not** a client-side canned animation: the browser renders only what has arrived.
- **No MQTT broker exists in this slice**, and the UI and docs must not say one does. The feed is labelled "simulated UNS (replay)". MQTT stays optional (Section 7).
- **Subscription:** `lss/port-alder/#`. Topics are those in virtual-plant §8–§9, for example `lss/port-alder/assembly/cell-a/state`, `.../assembly/cell-a/op40/nutrunner/state`, `.../assembly/cell-b/state`, `.../assembly/cell-b/count`, `.../mes/serial/released`, `.../qms/hold`, `.../wms/stock/CMP-BLOWER-VENT`, `.../wms/rack/RK-101`, `.../cmms/workorder/WO-7781`, `.../edi/866/normalized`. No command topics. A topic the replay doesn't emit is not invented for the dashboard.

**Run paths (selected in the browser; each starts a new `run_id`).**
- **Initial state:** 08:00, clock frozen, Cell A and Cell B both healthy and running, confirmed order of 36 for `SHP-0920` shown, no fault and no risk label (Section 4).
- **Steady state, no fault:** releases the clock with no incident injected.
- **Start disruption** (explicit): injects Cell A `DOWN` at 08:00, then one of: **no action**; **scripted approval at 08:20** (the replay's `recovery` run); **scripted approval with +7 min delay**. The approval is a replay-script input, labelled "scripted"; this slice has **no approval card and no write path**.
- **Pause / reset.** Pause freezes the replay clock server-side and shows "Paused". Reset discards the run, returns to the frozen 08:00 healthy state under a new `run_id`; the browser ignores any message from an older `run_id`.

**Disconnect, reconnect and resume.** The SSE event ID carries `run_id` and `cursor`. On reconnect the browser sends its last cursor; the server sends a **snapshot** (retained topic values as of that cursor) and then resumes from the next cursor. Counts and progress are keyed on `event_id` / `idempotency_key`, so a redelivered event never counts twice. If resume isn't possible (unknown run, cursor gap), the dashboard shows a clear **degraded / reconnecting** state with the last good as-of time, never silently stale numbers.

**Default dashboard (materials manager / flow operator).**
- **Meet the plant** overview, then a **two-line map** (Cell A, Cell B) with each line's status from its state topic.
- **Work remaining and at risk:** slots remaining of 36; slots at risk as derived by the replay's deterministic impact rules (12 premium in S1), never pre-labelled.
- **Order and rack progress vs 36 due:** modules released, racks `RK-101`…`RK-106` filled.
- **09:20 dock readiness cutoff:** projected readiness and slack from the replay's projection.
- **Released vs held** stock and holds, only as present in the data (QMS holds, WMS stock); never merged.
- **Alerts with action and owner context**, e.g. Cell A down with `WO-7781`'s 10:15 as an estimate; the 08:20 decision deadline and its owner; at a miss, the human options from virtual-plant §6 listed, not chosen.
- **Expandable live feed:** topic, payload, quality, `source_ts`, `ingest_ts`, server publish and browser receive wall-clock time, freshness and cursor.

**Display rules.**
- All panels read the **same events and the same simulated clock**. Simulated time and actual wall-clock arrival are shown and labelled separately; only simulated time drives the plant view.
- Freshness uses each topic's `max_age_s` (virtual-plant §9) against the simulated clock. **Missing, stale or non-`GOOD` data is never shown as healthy**: it shows as unknown, stale or uncertain.
- **No fake KPIs:** a value the replay or stream doesn't provide is shown as "not available", not estimated. **No direct plant or mock-system writes** from the browser.

**Review checks (historical reference; they applied to the retired standalone CLI. The current S1 gate checks are in Section 4g).**

| Check | Expected |
|---|---|
| Healthy no-fault | Both cells running throughout; 36 ready by 09:20; no alert or incident |
| Cell A stops | Cell A `DOWN` at 08:00; 12 premium slots (3, 6 … 36) shown at risk |
| Cell B progress | Cell B counts, released modules and rack fill advance as events arrive |
| No action vs scripted approval 08:20 | No action: 12 not ready at 09:20, shown as a miss, no automatic partial. Approval: ready 09:14, slack 6 min |
| Late (+7 min) | Ready 09:21, cutoff missed by 1 min; human options listed only |
| Reconnect | Disconnect mid-run, reconnect: snapshot + resume, final counts equal an uninterrupted run, no duplicates; forced resume failure shows degraded |
| Pause / reset / stale | Pause shows paused; reset returns to healthy 08:00 under a new `run_id`; a withheld topic turns stale, not healthy |

**Still mandatory afterwards.** The full step 2 trace system and its gate, then step 3 evals, step 3a tools and every later gate, are unchanged and still come first for anything beyond this review. The trace explorer, Eval Results and MAS views keep their Section 4d staging.

**Approvals.** Building the slice and **deploying it privately on the VPS** (Section 4d hosting rules) are two separate go-aheads from Jing. Section 4g records the current implementation. *D-022* removed this standalone slice from the current tree; git history keeps it.

## Section 4f: standalone Tier 2 replay (v0.8)

**Why.** S1 and S2 each happen inside one company, where the facts are already in the plant's own records. In a Tier 2 hold, the facts that matter come from **another company**, arrive at **different times**, and must be **linked** before anyone knows the local impact. That chain of evidence is where a multi-agent system or a knowledge graph might add value. It is also where they could look better than they are on S1 alone. T2 is a fixed, deterministic case that every compared configuration must face before the step 5 or step 6 results are judged.

**What it is and isn't.**
- **Independent and additive.** Scenario `T2_supplier_hold` has its own fixture (`plant/tier2-supplier-hold.json`). It never reads `plant/virtual-plant.json`, and Line A results do not change. It **does not replace S1 or S2**, which remain the MVP scenarios.
- **Synthetic fixture.** Every site, lot, ASN, shipment, supplier, carrier and rate card (`RC-SYN-TR-01`, `RC-SYN-EX-01`) is invented. Prices are illustrative and say nothing about real freight costs or willingness to pay. The fixture holds **declared inputs only**: site records, lead times, pickup windows, rates and the two inbound messages. The shortage, the donor's spare, every logistics time, the approval deadline, met/short per commitment and every cost are **derived** by the replay, not stored.
- **Out of scope.** No Tier 3 or deeper supply chain, and no full-shift simulation: the scenario runs from 09:00 to the 13:00 shipment cutoff only. No agents, no LLM, no graph, no external API, no broker and no writes. The approval is a **scripted** replay input, labelled as such.

**Two plants, two commitments.**

| Plant | Commitment | Starting position |
|---|---|---|
| Local (`PLANT-NORTH`) | 12 premium parts kitted by **12:00** for `SHP-N-4410` (shipment cutoff 13:00) | 4 released on hand + inbound lot `IN-LOT-2208` (8, ASN `ASN-T1-5521`); healthy plan covers 12 exactly |
| Donor (`PLANT-SOUTH`) | 8 for its own shipment `SHP-S-7302` | 12 released → spare 4 (derived) |

**Milestone timing (simulated event time / available-at time).**

| Time | Milestone |
|---|---|
| 09:00 | Healthy start; nothing on hold, no incident |
| 09:00 / ingested 09:05 | **Tier 2 hold notice** (`T2-LOT-7731`). It names only the Tier 2 lot: no Tier 1 lot, ASN or shipment |
| 09:12 / ingested 09:15 | **Tier 1 lot confirmation**: inbound lot `IN-LOT-2208` on `ASN-T1-5521` contains `T2-LOT-7731` |
| 09:15 | **Impact derived** (shortage 8 = demand 12 − released 4 − unaffected inbound 0), citing both messages as evidence. Not knowable earlier |
| 09:30 | Scripted approval of one option (none for `wait`) |
| Transfer pickup window 09:45–11:00; express 10:00–11:00 | Pickup → arrived → received → quality released → **kitted**. Parts count toward the commitment only once kitted, not when received |
| 12:00 | Need-by checkpoint: met or short for each plant |
| 13:00 | Shipment cutoff (end of the review range) |

**Evidence and availability as of.** The impact exists only once **both** messages are available, and it cites them (evidence sequence numbers). A view as of time *t* sees only events whose event time **and** available-at time are ≤ *t* (Section 4). Before 09:15, the affected lot, ASN, shipments, shortage and every result are `unknown`, not hidden-but-present. Stage times appear only once their event is visible. Met/short and cost appear only at the 12:00 checkpoint.

**Measured outputs (default 09:30 scripted approval; historical reference, not the current gate — see Section 4g "Gate checks").** These are the four option outcomes the standalone replay produced. They were covered by `plant/tests/test_tier2_replay.py` and `plant/tests/test_tier2_server.py` and printed by `python3 -B -m plant.tier2_replay all --summary`; *D-022* removed that code from the current tree, and git history keeps it. The table remains the reference record:

| Option | Local (`SHP-N-4410`) | Donor (`SHP-S-7302`) | Kitted / slack | Synthetic cost |
|---|---|---|---|---|
| `full_transfer` (8 from donor) | **Met** | **Short 4** | 11:50 / 10 min | $600 |
| `spare_transfer` (4 from donor) | **Short 4** | **Met** | 11:50 / 10 min | $500 |
| `express_replacement` (8 from alternate source) | **Met** | **Met** | 11:55 / 5 min; approval deadline **09:35** | $3,320 |
| `wait` | **Short 8** | **Met** | — | $0 |

Only express saves both commitments, at the highest cost. It also has the tightest deadline: approved at 09:35 it still meets with 0 min slack. Approved at 09:45 it kits at 12:10, misses the local commitment and is still charged. If a pickup window is missed, nothing moves and nothing is charged; no service outside a declared window is assumed.

**Interactive point-in-time browser review (`/tier2`, retired by *D-022*; `/tier2` now redirects to `/` and `/api/tier2` returns 404).** This view was served by the loopback preview server: a page at `/tier2` and a stateless, GET-only `GET /api/tier2?option=…&as_of=HH:MM`. The reviewer picks an option and moves an as-of slider between 09:00 and 13:00 in 1-minute steps. Each view is **computed on request** from the replay events visible at that time. It is **not a live UNS stream** for this scenario: no SSE, no replay clock and no shared run state, and it never touches the Line A session. The page is labelled "point-in-time replay review", synthetic, no agents and no writes. The checks were in `plant/tests/test_tier2_server.py`: no leak at 09:14, impact at 09:15, received distinct from available at 11:20, results only at 12:00, every minute and option leak-free, strict parameter validation, GET-only, and loopback host check.

**Calculator now, solver later.** The current replay is a **deterministic calculator**: fixed lead-time arithmetic, pickup windows and quantity rules. It is not the constraint solver, and it doesn't search for or rank plans. When the step 3a typed tools exist, feasibility for T2 options comes from the deterministic solver behind `verify_recovery_option` (*D-004*; OR-Tools CP-SAT is the proposed default, Section 7). The calculator's outputs above become the **reference expectations** that the solver and the eval harness must reproduce on this fixture. No LLM decides feasibility, and the scripted approval stays a stand-in until the approval-gated write path exists.

**Unchanged.** The step 2 trace gate, step 2a, step 3/3a, and the agent, MAS and graph gates (steps 4–6) are exactly as before. T2 traces and evals arrive with those steps; T2 doesn't skip or satisfy any of them. The PRD is not edited.

**Approvals.** Jing explicitly approved this plan and the deterministic Tier 2 simulation. The standalone Tier 2 preview was first deployed privately in release `62d580b`; the current VPS release, `d877208`, still serves `/tier2` beside the shared world. Its removal (*D-022*) is undeployed and needs a separate go-ahead from Jing.

## Section 4h: status of the week (v0.12)

**Status.** One week is the **chosen ceiling** on prototype complexity, not a proven minimum horizon. This is a capstone design, not permission to build. It does not block or change the S1 canonical recovery (Cell A down, Cell B recovery, ready 09:14, binding `CMP-BLOWER-VENT`), the step 1–6 gates, the *D-023* reconciliation gate, S2, T2, the existing golden examples or the eval pack. Each build piece needs Jing's go-ahead, not before the step 3a tools and solver exist. A larger horizon, more parts, more tiers or more cells needs a new decision.

## Section 4i: status of the acceptance tests (v0.13)

**Status.** For S1, the canonical replay's tests cover the replay-level parts of AT-12 to AT-16 from the command line only. There is no demo UI or eval harness, and canonical S1 trace coverage is not on `main`. No acceptance test is claimed as passed until reviewed against the demo and the harness. For S2 and the week, AT-12 to AT-16 remain review criteria.

**Validation status.** No agent has been scored. Scoring S1 runs needs validated canonical S1 traces and an approved, built harness. The shared-world replay reproduces S1 on the four canonical paths, so reconciliation no longer blocks S1. The S2 replay is computed from the same plant file and reproduces its numbers, which meets *D-023* for S2.

## Other lines reworded in v1.0

The earlier wording of single lines elsewhere in the plan.

- `# FlowState MVP: Project Plan (Draft)`
- **Targets, not results.** The run outcomes in virtual-plant §6a are acceptance targets until step 1 is built and passes; none is validated yet.
- `## 4a. Trace system (step 2; S1 implemented in this branch, pending review)`
- **PRD S1 (2027-01-01, *D-032*; signed off by Jing 2027-01-01).** The same tool now traces `s1_normal`, `s1_no_action`, `s1_reroute` and `s1_reroute_late`. They use schema `s1-trace/0.2.0`: one outcome per shipment, a `human_decision_open` flag, approvals that must match an offered feasible plan, and one linked action for kitting and for each rerouted run. Tests are in `plant/tests/test_s1_prd_trace.py`. The notes below describe the earlier Line A runs, which stay on `s1-trace/0.1.0` as regression checks.
- **MCP (optional, later).** MCP is a planned **optional transport adapter**, added only after the tool semantics stabilize. If compatible, it is aligned with the step 7 isolated external-client trial. Until then, **direct Python calls remain the default**.
- `## 4d. Demo app and visualization (new in v0.6; planned, not implemented)`
- `## 4e. First private browser review: live simulated UNS and operations dashboard (step 2a, v0.7 slice, historical; retired by D-022)`
- `## 4f. Tier 2 supplier-lot hold: cross-company comparison scenario (T2, v0.8 standalone replay, historical; retired by D-022)`
- `## 4h. One-week capstone follow-on (WK; scope limit accepted in *D-027*; each build step needs its own go-ahead)`
- The build follows one sequential track in the [build plan](../PROJECT-PLAN.md): replay → traces → evals and scripted baseline → typed tools → one agent → MAS → MAS plus graph → Agent Zero. The scripted baseline is a no-AI script calling the same tools as the agents. Typed tools are read-only functions with fixed fields and are the only way agents touch plant data. Agent Zero, an open-source agent framework, is audited in isolation on synthetic data and enters the demo only through a separate decision. Each step changes one thing and needs its own go-ahead.
- 2 | LLMs | A stronger model for planning and orchestration, a small fast one for extraction
- 4 | Solver | OR-Tools CP-SAT. For S1, exact schedule arithmetic instead (*D-033*)
- 5 | UI | One web app with four views (Operations, MAS, Raw trace explorer, Eval Results) as a simple browser client over a small backend; optional SSE for live updates (Section 4d). Was "simple Python web UI (e.g. Streamlit)" before v0.6
- 6 | Event stream | JSON event replay on a simulated clock; MQTT optional. **v0.7:** for step 2a, the replay publishes server-side into a simulated UNS delivered to the browser over SSE; no MQTT broker is built or claimed (Section 4e)
- 10 | Tool transport | Direct Python calls by default; MCP an optional adapter later, once tool semantics stabilize (Section 4c)
- 12 | Cross-company scenario (v0.8) | `T2_supplier_hold`: synthetic, stdlib-only deterministic calculator now; solver-backed feasibility once step 3a tools exist; standalone point-in-time review retired by *D-022* (Section 4f); shared-world SSE review (Section 4g)
- Go-ahead for work beyond Line A slips | Only the Line A replay proceeds; the S2 replay and steps 2–7 wait for their own go-ahead. No workaround builds
- Line A work drifts into S2, agents or the MAS | Line A scope is fixed by *D-016*; anything wider needs a new go-ahead from Jing
- Agent Zero brings in unsafe behaviour | Isolated audit first; no demo use without a new decision
- The step 2a slice is taken for a live plant, a real broker or a finished trace system | Labelled "simulated UNS (replay)"; no MQTT claimed; step 2a does not meet the step 2 gate or open step 3
- Removing the standalone S1 and T2 code drops their dedicated regression tests | Git history keeps the code and tests; Sections 4e and 4f keep the historical reference outcomes; the S1 and T2 gates are checked against the shared-world outcomes (Section 4g "Gate checks"), whose listed coverage gaps must close first; the shared-world tests check that the historical fixtures stay unchanged (*D-022*)
- The one-week follow-on (WK) pulls effort from S1/S2 or grows into planning software | Accepted as the scope limit, design only (*D-027*); not before step 3a; it blocks no gate; a hard scope ceiling with no MRP, auto-purchasing, production change or new integration (Section 4h)

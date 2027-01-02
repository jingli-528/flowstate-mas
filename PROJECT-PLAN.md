# FlowState MVP: Project Plan (Draft)

**Version:** v0.14 draft · **Date:** 2027-01-01 (v0.13: 2027-01-01, v0.12: 2026-12-31, v0.11: 2026-12-14, v0.10: 2026-12-13, v0.9: 2026-12-13, v0.8: 2026-12-13, v0.7: 2026-12-12, v0.6: 2026-12-12, v0.5: 2026-12-12, v0.4: 2026-12-12, v0.3: 2026-12-05, v0.2: 2026-12-05, v0.1: 2026-11-30) · **Based on:** [PRD.md](PRD.md) v0.3 (original baseline), plus the v1.1 WK addendum (now PRD v1.9 Appendix C.2)
**Status:** Draft. v0.3 replaced the two-track split with one sequential track (*D-015*, which supersedes *D-011*). v0.4 (*D-016*) records Jing's review outcome and adds a mandatory trace-system step and the eval approach. v0.5 (*D-017*, proposed) adds an explicit typed-tool substep (step 3a) before the first LLM agent, fixes how the knowledge graph sits behind tools in step 6, and plans MCP as an optional later transport adapter. v0.6 (*D-018*, proposed) plans **one demo web app with four views** (Operations, MAS, Raw trace explorer, Eval Results), stages each view behind an existing step, and plans private hosting on the **existing Hostinger VPS** (Section 4d). v0.7 (*D-019*, proposed) specifies the **first private browser review** (step 2a, Section 4e): a replay-driven, genuinely streaming simulated UNS feed and a default operations dashboard, placed after a minimal event/trace contract and before the full trace system, evals and MAS. v0.8 (*D-020*, accepted) adds an **independent, synthetic Tier 2 supplier-lot hold scenario** (`T2_supplier_hold`, Section 4f) as a **cross-company comparison gate** that must be run before the MAS (step 5) or MAS + graph (step 6) is judged. It is additive: it replaces neither S1 nor S2. Jing explicitly approved the plan and the deterministic Tier 2 simulation. MVP scope, S1/S2, the existing step gates (including the trace and agent gates), contracts, the optional MCP plan and the PRD are unchanged.

**v0.9 status (2026-12-13; historical, superseded by the current status below).** Accepted decision *D-021* makes the shared-world replay the default loopback browser review (Section 4g). The standalone S1 and T2 previews and CLIs serve regression checks. The S1 and T2 implementations are in the local `main` history. The current private VPS release, merge commit `62d580b`, serves the standalone S1 preview at `/` and T2 at `/tier2`. The shared-world preview is built in the current branch and is undeployed. Deployment requires separate approval.

**v0.10 status (2026-12-13).** Accepted decision *D-022* keeps only the shared-world simulation runnable in the current tree. The standalone S1 and T2 replays, their CLIs, browser views, API routes and dedicated runtime tests were removed; they remain in git history. Old page bookmarks (`/line-a`, `/index.html`, `/tier2`) redirect to `/`; the old API paths return 404. The historical fixtures, the virtual-plant and review-case model tests, and the decision history stay. *D-022* supersedes only the part of *D-021* that kept the standalone previews and replays for regression checks. Scope is unchanged. The step 1 (S1) and T2 replay gates are now checked against the shared-world outcomes in Section 4g, under the same determinism and no-leak standards; the standalone numbers in Sections 4e and 4f stay as historical reference. S2, the T2 comparison gate and the trace, eval, tool and agent gates are unchanged.

**v0.14 (2027-01-01, docs only, pending review).** PRD v1.12 moves component, scope, data and market detail into Section 4k, unchanged. No step gate, scenario, number or go-ahead changes.

**v0.13 (2027-01-01, docs only, pending review).** PRD v1.10 moves the per-agent prompt strategy into Section 4j, unchanged. PRD v1.9 moves the demo requirements and acceptance tests AT-01 to AT-16 into Section 4i, in the v1.8 wording, which covers four S1 paths in AT-13 and adds detail to AT-05; no test or threshold is loosened. The one-week scenario is the prototype's starting design scope (PRD v1.3 onward), so where Section 4h says "follow-on", the PRD governs its timing. No step gate, scenario, number or go-ahead changes.

**v0.12 (2026-12-31, docs only, pending review).** Proposed *D-027* adds Section 4h: one bounded **one-week follow-on (WK)** on the shared world, the chosen ceiling on capstone prototype complexity. It is a design, not a build go-ahead. It changes no step gate, S1, S2, T2 or the golden set, and the *D-023* reconciliation gate still applies before the step 3 harness scores real runs. Since v0.11, the S1 trace system was merged in PR #5 and PRD v1.0 with the first eval pack in PR #6. The status and deployment lines below are historical and are not re-verified here; this update makes no deployment claim.

**v0.11 status (2026-12-14; historical).** Jing **accepted the S1 replay** (`normal`, `line_a_outage`, `line_a_repair`; Section 4g) on 2026-12-14 and authorized the **step 2 trace system only**, for S1. The authorization does not cover evals (step 3), S2, deployment, a UI or trace viewer, or OpenTelemetry or any other export. The S1 trace emitter, validator and CLI (`plant/s1_trace.py`, Section 4a) are implemented in this branch, undeployed, and **pending Jing's review**. The step 2 gate is not claimed until that review. Scope, PRD and every other gate are unchanged.

**Deployment (current).** The private VPS runs merge commit `d877208`: the shared world at `/` plus the old standalone routes (`/line-a`, `/tier2` and their APIs). The *D-022* cleanup is not deployed; deploying it requires Jing's separate approval.

The S1 trace system is signed off. The eval harness, typed tools and scripted baseline are built for S1 and S2 and await review (Sections 4b, 4c). Traces for T2 and agents, plus the agents, MAS, graph, MCP adapter and Agent Zero audit, remain planned. Step gates, including the D-020 cross-company comparison requirement, continue to apply.

---

## 1. Goal

Build a demo of the PRD's MVP loop on synthetic data:

> **Disruption detected → blast radius traced → recovery options generated → feasibility checked by a solver → options costed with citations → ranked decision brief → human approves → plan executed into mock systems → outcome logged.**

This covers **US-001 to US-007 (all P0)**. US-008 (memory) and US-009 (policy weights) are stretch goals.

**Demo success criteria**
- S1 (machine outage) and S2 (inbound delay) each run end to end, from disruption to approved plan, in **under 20 minutes** including human review.
- Blast-radius recall **≥ 98%** and extraction field F1 **≥ 95%** on the labelled scenario set.
- Every displayed option has a solver verdict; every cost or fact has a citation or says "unknown".
- Zero writes to mock systems without an approval.
- The demo passes the acceptance tests AT-01 to AT-16 (Section 4i). S3 and S4 come only after S1 passes; backlog cases aren't built.

## 2. Roles

| Who | Role |
|---|---|
| **Jing** | Reviews and approves: gates, PRs, decisions. Only Jing merges. |
| **Hermes** | Coordinates delivery: branches, task briefs, commits, PRs, status to Jing ([AGENTS.md](AGENTS.md)). |
| **Claude Code** | Edits code and docs and runs tests on Hermes's branches. Codex takes over only on usage limits (*D-012*). |
| **Claude, as development chief of staff** | Helps plan, review and keep the docs consistent. It sits **outside the runtime**: it is never a FlowState agent and never touches an incident. |
| **Runtime orchestrator** (FlowState component) | **Owns the incident** at runtime: incident state, step order, the decision brief. |

## 3. Build sequence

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
| **3** | **Eval harness and scripted no-agent baseline.** One command scores every scenario from its traces (Section 4b). The baseline is a fixed script that calls the same tools (the step 3a typed tools: impact rules, solver, optional costing) with no LLM, and reuses the shared IDs from step 1. S1 first. | **S1 and S2 built (2027-01-01), pending Jing's review:** `evals/scorecard.py`, `core/baseline.py`, [scorecard](evals/results/baseline.md). | Baseline scorecard recorded for S1; S2 is added once the S2 replay and its traces exist. |
| **3a** | **Typed tool layer (substep of step 3, new in v0.5).** After the S1 trace and eval foundations, and before the first LLM agent: define and build a minimal set of typed, read-only tools as **normal Python functions** for the no-agent baseline, with a draft catalog mapping each agent role to its tools (Section 4c). Each tool passes **contract tests before any caller is enabled**. | **S1 and S2 built (2027-01-01), pending Jing's review:** seven tools in `core/tools.py`; contract tests pass. | Every catalog tool passes its contract tests on the S1 fixtures (schema, as-of filtering, missing/unknown handling, trace IDs and evidence, freshness, read-only and side-effect-free); the scripted baseline runs only through these tools. |
| **4** | **One agent.** A single LLM agent with the same tools (step 3a), called directly as Python functions. | Planned. | Same evals run; results compared with the baseline. |
| **5** | **Minimal multi-agent system (MAS).** Intake → impact → planner → solver → commercial → orchestrator → human approval → execution (*D-008*), with the runtime orchestrator owning the incident. Workers use the same step 3a tools. | Planned. | AT-01 to AT-08 pass; compared with step 4. |
| **6** | **MAS + knowledge graph.** The only change is a graph over the same records and shared IDs, used as a **backend behind bounded read-only tools**, not as a tool or an agent itself (Section 4c). | Planned. | Incremental comparison with step 5 on the same evals; graph-backed tools pass the same contract tests as their step 3a versions. |
| **WK** | **One-week capstone follow-on (scope limit accepted, *D-027*; not built).** The shared world over 7 calendar days, with one policy-controlled part, comparing the baseline, one agent and the MAS (Section 4h). | Not built. Each piece needs Jing's go-ahead, not before step 3a tools and the solver exist. | No gate. It opens or blocks no step and is never a precondition for S1 or S2. |
| **7** | **Agent Zero.** First an **isolated audit** (sandbox, synthetic data only, no secrets, no repo write access, no network writes). Then, optionally, the same-eval comparison. If compatible, this isolated external-client trial is where an optional MCP adapter over the read-only tools would first be tried (Section 4c). | Planned. | Audit findings reviewed by Jing. It enters the demo path only through a new decision. |

**Fixed in every step:** the solver decides feasibility, not the LLM (*D-004*). A person approves every write. External messages are drafts only. There are no PLC or equipment commands. From step 2 on, every run writes a trace. From step 3a on, the scripted baseline, the single agent and the MAS use the same tools and the same evals; no agent gets a tool that writes.

**Scenarios and gates (unchanged from *D-014*):** S1 then S2 are the MVP. S3 (delivered lot fails receiving) and S4 (roster double booking) are follow-ons. They're built only after S1 passes AT-01 to AT-07 (step 5 or later; this was "step 4" before the v0.4 renumbering), and they're the first thing dropped if time runs short. The backlog cases (supplier cancellation, OEM-confirmed release revision) are written down only. Every case runs alone on 2 cells and 3 SKUs. The earlier, larger plant-data target (about 30 parts, 2 OEMs, 20+ seeded variants, about 40 messages) is kept as a later eval-set extension. It needs its own review and doesn't change the demo plant.

## 4. Demo initial state and replay rules

Details are in [docs/virtual-plant.md](docs/virtual-plant.md) §6a and the acceptance tests in Section 4i.

- **Normal state first.** The demo opens at **08:00, with the clock frozen**, showing the plant running normally. Both cells are running, the confirmed order is shown, and the history panel shows real synthetic evidence (event-derived, not hand-labelled). Nothing is marked at risk.
- **Explicit start.** The presenter clicks **"Start incident"**. That injects the raw Cell A down event (PLC `DOWN`, nutrunner fault) at 08:00 and releases the clock. No fault exists before the click.
- **Impact is derived, not labelled.** The 12 premium slots on `SHP-0920` are found by deterministic rules over the authoritative records (MES slots, the confirmed EDI order, WMS racks), not by AI and not from a risk flag already in the data.
- **No-fault eval run.** The eval harness starts the no-fault run's clock programmatically (or through a separate eval control). It does not depend on leaving the demo on its frozen 08:00 screen.
- **Determinism.** Event times are fixed offsets in the scenario script. Events are ordered by simulated time, then a stable, script-assigned sequence number as tie-breaker. A view or agent deciding as of time *t* sees only records whose event time is ≤ *t* and that were available (ingested) by *t* (no future leakage).
- **Targets, not results.** The run outcomes in virtual-plant §6a are acceptance targets until step 1 is built and passes; none is validated yet.

## 4a. Trace system (step 2; S1 implemented in this branch, pending review)

**PRD S1 (2027-01-01, *D-032*; signed off by Jing 2027-01-01).** The same tool now traces `s1_normal`, `s1_no_action`, `s1_reroute` and `s1_reroute_late`. They use schema `s1-trace/0.2.0`: one outcome per shipment, a `human_decision_open` flag, approvals that must match an offered feasible plan, and one linked action for kitting and for each rerouted run. Tests are in `plant/tests/test_s1_prd_trace.py`. The notes below describe the earlier Line A runs, which stay on `s1-trace/0.1.0` as regression checks.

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

**Why it's mandatory.** The evals in step 3 onward score what a run actually did. Without a trace, a comparison between the baseline, one agent and the MAS rests on final outputs alone and can't show where a run went wrong.

**Format.** One local JSONL file per run, one record per line. Each record carries a `trace_schema_version`. The schema changes only through a reviewed PR, like the contracts in Section 5. Traces stay on local disk. **OpenTelemetry export is optional**, a possible later adapter over the same records, never a requirement for any step or gate.

**Each trace records:**

| Area | Content |
|---|---|
| Identity | `trace_id` (one per run), `span_id` per step, `parent_span_id` for nesting; `scenario_id` and `run_id` (e.g. S1 / `recovery`); the code and fixture versions used |
| Time | **Simulated event time** and **available-at (ingest) time** for every record a step read, plus a stable sequence number, so the trace order is deterministic and replays as (time, seq), consistent with Section 4. Wall-clock time may be recorded but is never used for ordering or scoring |
| Tool calls | Tool name, inputs, outputs (or references to them) and the **evidence IDs** (record IDs) each call read |
| Solver | The verdict for each option, its **binding constraints** and the solver version |
| Decisions | Each recommendation and decision, with the evidence IDs it cites |
| Approvals and writes | Each approval (approver, token, time) and each write, with the write **linked to its approval**. A write with no linked approval fails validation |
| Errors | Error type and a **sanitized** message (no secrets, tokens, keys or personal data) |
| Outcome | The run's final outcome and its status: `pass`, `fail` or `skip` |

**Never in a trace:** hidden model reasoning (chain-of-thought), secrets, tokens or `.env` values. An agent's visible outputs and tool calls are recorded; its private reasoning is not.

**Fail and skip semantics.**
- A run that errors, or whose trace is missing a required field, is a **fail**, never silently dropped.
- A **skip** is recorded explicitly with a reason (e.g. a step that doesn't exist in the scripted baseline). Skips are reported separately and never counted as passes.
- An agent that **abstains** (says "unknown" or declines to recommend) is recorded as an abstention, distinct from both pass and fail.

**Built alongside the replay.** While the Line A replay is built in step 1, its event records keep the fields a trace needs (event time, available-at time, sequence number, record IDs), so step 2 wraps the replay instead of reworking it. Step 2 itself starts only after step 1's gate passes and Jing approves.

## 4b. Eval approach (step 3 onward; S1 and S2 code checks built, pending review)

**Implementation (2027-01-01; pending Jing's review).** `python3 -B -m evals.scorecard` runs a controller on 15 golden cases (12 S1, 3 S2), the PRD's setback path and S2 with the trailer on time, five times each, and scores the traces. Run traces use schema `flowstate-run/0.2.0` (`core/runner.py`), which adds tool calls, briefs, approvals and mock writes to what the replay traces hold. Not built: the judge, T2 cases, G16, and the 15 `later` questions. The rules below are unchanged.

- **Built locally.** Evals are Python scorecards in `/evals`, run by one command over the traces, plus a set of **human-labelled, held-out examples** that no prompt, few-shot example or tuning step sees. **Microsoft Foundry built-in evaluators are not used.**
- **Objective checks are code, not judgement.** Anything that code or the solver can decide is checked deterministically: replay determinism, no future leakage, blast-radius recall, extraction F1, a solver verdict for every displayed option, binding constraints present, every cost cited or "unknown", and no write without a linked approval. A model never grades these.
- **Subjective checks are kept separate.** Wording of the decision brief and the quality of cited evidence (is it relevant, sufficient, accurately summarized) are scored against a written rubric, with human labels as the reference. They are reported in their own section of the scorecard and never mixed into the objective pass rate.
- **Optional offline comparison with TypeSafe Jev.** Opt-in only. After human-labelled traces exist, TypeSafe Jev may be tried **offline** on the subjective checks, scoring **stored synthetic outputs** only. It is **not a local or deterministic judge**: it may run through a hosted API, and only if that use is explicitly authorized. It is **not a dependency and not a production or step gate**. If tried, it is compared with the human labels **and** with a simpler baseline grader, reporting false passes, false fails and abstentions; disagreements with the human labels are reviewed by a person; and the tool version, cost and latency are recorded. It only gets a larger role through a new decision.

## 4c. Typed tool layer (step 3a; S1 and S2 built, pending review)

**S1 implementation (2027-01-01; pending Jing's review).** `core/tools.py` has the four tools below plus three: `lookup_contract` returns one clause word for word, `get_inbound_record` returns a load as planned, and `check_inbound_supply` says whether parts arriving at a given time are usable in time. No tool knows a revised ETA: the caller must read it from the message. Inputs and outputs are Python dataclasses; the JSON Schemas in `/contracts` (Section 5) are not written yet. The checker uses the plant's own scheduler, not OR-Tools (*D-033*). The fixture's stored S1 answers are removed before any tool loads it, and a test proves it.

**Why a separate substep.** The one-change-per-step comparisons (scripted baseline → one agent → MAS) only mean something if every caller uses the same tools. Building and testing the tools before the first LLM agent means step 4 changes only the caller, not the tools.

**What a tool is.** A normal, typed Python function (typed inputs, typed outputs that follow the Section 5 contracts) that the scripted baseline calls directly. No agent framework, no LLM and no transport layer is needed to call it. Agents in steps 4 and 5 call the same functions directly.

**Draft tool catalog (illustrative).** Names, inputs and outputs are placeholders for review, not frozen contracts.

| Role (caller) | Tool (illustrative) | Inputs | Outputs | Permission |
|---|---|---|---|---|
| Impact worker; orchestrator | `get_shipment_status` | `shipment_id`, `as_of` | status, slots, dock cutoff, readiness, evidence IDs, freshness | Read-only |
| Impact worker (primary) | `trace_impact` | `event_id`, `as_of` | `ImpactResult`: affected parts, seats/slots, racks, shipments, customer commitments; evidence IDs, freshness | Read-only |
| Verifier (called by the orchestrator, or by the baseline script) | `verify_recovery_option` | `RecoveryOption`, `as_of` | `VerificationResult`: feasible, binding constraints, solver version | Deterministic solver; side-effect-free |
| Commercial (optional) | `lookup_cost` | `option_id`, cost category, `as_of` | amount or `"unknown"`, citation | Read-only |
| Approvals and execution | *not in the agent catalog* | — | — | Approval UI and the approval-gated write path stay separate; no agent tool writes or approves |

**Rules for every tool.**
- **Trace IDs and evidence.** Each call writes a trace span (Section 4a) with its `trace_id` and `span_id`, its inputs, its outputs, and the **evidence IDs** (record IDs) it read.
- **Known as of, and freshness.** Every tool takes `as_of` and sees only records with event time ≤ `as_of` that were available by `as_of` (Section 4). Each output reports its data freshness (the available-at time of the newest record used).
- **Missing and unknown.** A missing record or an unknown value is returned explicitly (`missing` / `"unknown"`, with the reason), never guessed, defaulted or silently dropped.
- **Read-only and side-effect-free.** No tool changes plant, mock-system or fixture state. The same inputs on the same fixture and `as_of` give the same output.
- **Contract tests before a caller is enabled.** A tool is available to a caller (baseline, agent or MAS worker) only after its contract tests pass: input/output schema, as-of filtering (no future leakage), missing/unknown cases, trace and evidence fields, freshness, determinism and an unchanged state before and after the call.
- **Same tools, same evals.** The scripted baseline, the single agent and the MAS use the same tool set and the same evals; the tool-set version is recorded in each trace.

**Knowledge graph (step 6 only).** The graph is introduced only at the existing MAS + graph step. It is a **backend behind bounded read-only tools**, not a tool and not an agent.
- **Impact worker: primary user.** Graph-backed traversal answers disruption → parts → seats/slots → racks → shipments → customer commitments, through the same `trace_impact` contract.
- **Recovery Planner: optional, secondary.** It may use a bounded graph-backed tool to list *candidate* alternate routes or released sources, and only after the impact has been validated. The solver still decides feasibility (*D-004*).
- **Orchestrator.** It delegates to the workers and consumes their evidence; it does not query the graph itself.
- **Bounds.** No free-form database or graph query from any agent, and no direct write. Graph-backed tools keep the step 3a contracts and must pass the same contract tests, on the same fixtures, as their non-graph versions.

**MCP (optional, later).** MCP is a planned **optional transport adapter**, added only after the tool semantics stabilize. If compatible, it is aligned with the step 7 isolated external-client trial. Until then, **direct Python calls remain the default**.
- **Adapter parity.** Over MCP, each tool gives the same outputs as the direct call on the same synthetic fixtures, `as_of` and trace context.
- **Limits.** Read-only tools only; no credentials passed through the adapter; no writes or approvals.
- **No runtime work approved.** The adapter, like the rest of this section, is planned only and needs its own go-ahead.

## 4d. Demo app and visualization (new in v0.6; planned, not implemented)

**One app, four views.** A single web app with four views that share one **run ID** and one **simulated timeline**. Selecting a run, or moving the timeline, moves every view to the same run and the same as-of time (Section 4). Every view **reads** traces, replay output and scorecards; none of them computes a feasibility verdict, an impact or a score of its own (*D-004*).

| View | Role in the demo | Content |
|---|---|---|
| **Operations** | **Main view**, required demo path | "Meet the Plant" overview; a two-line (Cell A / Cell B) floor map; the **09:20** dock readiness and loading cutoff with its countdown; shipment readiness for `SHP-0920`; **released versus held** stock (quality-released vs quarantine/hold, never merged); the **as-of** time and data freshness; the operator **approval card**; and an expandable **simulated UNS viewer** (topic, payload, source time, ingest time, freshness), labelled as simulated |
| **MAS** | Demo path once real MAS runs exist | An org chart in which the **orchestrator, workers, solver and human approver are visually distinct**. It animates **Sense → Know → Act** from the **actual handoffs recorded in the runtime trace** (spans and their parent links), not from a canned animation and not from internal model reasoning. Runs from the scripted baseline are **labelled "scripted"**. The animation **stops and waits at the approval node** until a person approves or rejects |
| **Raw trace explorer** | Inspection and debugging | Filters by run, span and phase; an event timeline in (time, seq) order; **sanitized** JSON for each record and its evidence IDs; playback controls (play, pause, step, speed); honours reduced-motion settings |
| **Eval Results** | **Separate tab, same app, outside the required main demo** | Reads **local, versioned scorecards** from the eval harness (Section 4b); the browser never scores. Compares baseline, one agent, MAS and MAS + graph **only as each is built**, and only on the same fixtures and versions. Shows pass, fail and skip (and abstentions) separately, and links every result to its trace. An optional compact closing result may end the demo |

**Rules for every view.**
- **Trace-driven, not staged.** Anything the MAS view or the trace explorer shows comes from a recorded trace span. A handoff with no span is not drawn. Hidden reasoning and secrets are never shown, because they are never in the trace (Section 4a).
- **Approval only through the approval card.** The approval card is the existing approval-gated write path (Section 4c), not an agent tool. No view writes to mock systems before a linked approval; the MAS animation and any write wait for it.
- **Honest states.** Paused, stale (freshness past its threshold), waiting-for-approval and failed runs are each shown explicitly; a failed or skipped step is never drawn as success.
- **Accessible.** Every control works from the keyboard; animations follow `prefers-reduced-motion` and can be replaced by step-through playback.

**Staging (each view needs its own go-ahead; no gate changes).**

| View | Earliest start | Depends on |
|---|---|---|
| Operations + synthetic UNS viewer | **v0.7:** after the minimal event/trace contract, as the step 2a review slice (Section 4e), **separately approved** (was: after the step 2 trace system is stable) | A thin S1 web slice streaming the S1 replay's events |
| Raw trace explorer | After the step 2 trace emitter exists | Real, schema-valid traces |
| Eval Results tab | After step 3 produces real scorecards | Versioned scorecards from the eval harness |
| MAS view | After step 5 produces real MAS handoffs | Recorded orchestrator → worker → solver → human spans |

**Hosting (planned only; no deployment or provisioning approved).**
- **Where.** The **existing Hostinger VPS** hosts the app, its backend, the replay, mock feeds, trace artifacts, and the eval runner and its results. No new host or cloud service.
- **Private first.** Access is private (e.g. an SSH tunnel or private network). If outside access is needed later, it goes through **one authenticated HTTPS ingress**; nothing else is exposed.
- **Isolation.** The app runs under its own **service account**, separate from Hermes and its GitHub token. Storage and internal services (replay, mock feeds, eval runner) listen on internal interfaces only.
- **Never exposed or present.** No public trace store, no public broker, no connection to a live plant, and no vault or secrets in the app or its artifacts. Data is synthetic only.
- **LLM APIs separate.** When agents exist (step 4 onward), their LLM API use is configured and authorized separately from hosting; the app itself needs no LLM key.
- **Client.** A simple browser client over the backend, with optional **server-sent events (SSE)** for live updates. **No message broker initially**; MQTT stays optional (Section 7).

**Acceptance checks (planned; run when each view is built).**
- **Trace-linked.** Every MAS handoff drawn and every eval result shown links to a trace span or scorecard entry in the same run ID.
- **Deterministic reconciliation.** Numbers in the views (slots at risk, readiness, released vs held stock, countdown) match the deterministic replay and its trace for the same run and as-of time; replaying the same run shows the same sequence.
- **No premature writes.** No write appears in the trace or mock systems before its linked approval; the MAS view stops at the approval node.
- **Accessibility.** Keyboard-only operation and reduced motion work across all four views.
- **States.** Paused, stale and failed runs are shown as such, on fixtures that force each state.
- **Deployment smoke test.** Only **after deployment is authorized**: a smoke test of the secured deployment (private access or the authenticated ingress, service-account isolation, internal-only services, no secrets in served content).

## 4e. First private browser review: live simulated UNS and operations dashboard (step 2a, v0.7 slice, historical; retired by D-022)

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

## 4f. Tier 2 supplier-lot hold: cross-company comparison scenario (T2, v0.8 standalone replay, historical; retired by D-022)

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

## 4g. Shared-world operations review (v0.9, D-021)

The default loopback dashboard at `/` streams one synthetic world from a frozen 08:00 baseline through a 17:00 demo window. The operator selects a disruption and a scripted response. Both lines, inbound and outbound loads, and the sister plant's commitment use the same clock, run ID and cursor. Line A builds 120 premium modules on `WO-A-001` for `OUT-0920`. On all seven paths, Line B builds 90 base modules on `WO-B-001` using independent kits, completes at 11:30, and stages `OUT-0944` at 11:50 before the 12:00 cutoff.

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

**Line A recovery (`line_a_repair`, Jing-authorized scripted path).** This path has the same start and the same injected 12:00 fault (script `line_a_fault`) as `line_a_outage`, and the two are identical until 12:10. At the 12:00 impact, both paths offer one decision-time option, `maintenance_repair`, which assumes approval at 12:00: resume 12:35, outbound ready 15:55, 3 modules not built by cutoff. No approval time can meet the cutoff, so both approval deadlines are "none". At 12:10 a separate scripted approval (simulation only, citing the impact) adds maintenance order `MWO-A-0001`. Line A comes back up at 12:45 and resumes 90 modules at 30/h. It completes at 15:45 and stages at 16:05, missing the 15:30 cutoff with 112 of 120 built (8 short at cutoff, 0 at 17:00). No action leaves 90 short at cutoff. Line B, its 12:00 commitment, the sister commitment, both work orders and both outbound loads are unchanged. No supply is added. The replay models outbound readiness and the cutoff only, not loading, departure or customer delivery.

*Implementation assumption (documented, not a product decision).* The repair durations are explicitly synthetic fixture inputs: `repair_min` 25 (swap the faulted controller for a stores spare) and `verify_min` 10 (first-off verification). Resume time, completion, readiness and the cutoff shortfall are derived from them. A recovery inside the 10-minute slack (resume by 12:10) was not modelled, because it is not believable after a separate approval. The cutoff event now counts modules finished before the cutoff minute, as the point-in-time view does. This changes the `trailer_delay` cutoff payload from 113 built / 7 short to 112 / 8; no table figure changes.

The 09:10 Tier 2 notice exposes the held motor lot. The Tier 1 confirmation at 09:45 links it to the inbound load and reveals the 75-part shortage. The decision-time options assume approval at 09:45. Express parts are forecast usable at 11:55 on that basis. The scripted approval shown from 10:00 carries a 12:10 usable-parts forecast. Express can avoid a stop with approval by 10:20 and meet the outbound cutoff with approval by 10:30. The sister shuttle preserves the donor's 40-part commitment by drawing only its 30 spare parts.

The shared world models logistics providers, services and trailers as first-class records. The approved alternate supplier, `SUP-ALT-VENTA`, has independent provenance through lot `T2-LOT-9150`. Synthetic lead times are 45 + 150 + 45 minutes for regular service and 20 + 75 + 35 minutes for express service, covering approval to pickup, transit, and receipt through release and kitting, respectively.

*D-022* retired `/line-a`, `/tier2` and their standalone replays from the current tree; old page bookmarks redirect to `/`, and the old API paths return 404. The shared-world calculator derives these synthetic results before step 3a solver integration. The demo has no plant commands. Step 2 review and subsequent gates still apply.

**Deployment.** The private VPS runs `d877208`: this shared world at `/` plus the old standalone routes. The *D-022* cleanup is undeployed and needs a separate approval.

### Gate checks (S1 and T2 replay gates)

The step 1 S1 gate and the T2 replay gate (Section 3) are judged against the table above. Each check is executable from the repo root with `python3 -B -m plant.shared_world all --summary` (outcome fields `line_stop_min`, `outbound_ready_at`, `on_time`, `short_qty`) and `python3 -B -m unittest discover -s plant/tests`. The standards are the same as for the retired standalone replays:

- **Deterministic.** Repeat replays of a path are equal; every path starts from the same 08:00 state; event IDs are unique and events are time-ordered.
- **No leak.** Shared-world events carry one time, `t`, which is when the fact becomes visible; it serves as the available-at time. A view or snapshot as of *t* contains only events and booked loads with time ≤ *t*, and no outcome. Checked every minute from 08:00 to 17:00 on every path.
- **Derived, not stored.** Outcomes, impacts, options and deadlines come from the calculator, never from the fixture.

| Gate | Paths | Expected (must match exactly) |
|---|---|---|
| S1 | `normal`, `line_a_outage`, `line_a_repair` | The Normal, Line A equipment fault and Line A scripted repair rows above. Before the fault, `line_a_outage` is identical to `normal`. `line_a_repair` is identical to `line_a_outage` before its 12:10 approval (events, snapshots and browser views, every minute), and its decision-time option and execution-time forecast are as stated above |
| T2 | `tier2_wait`, `tier2_regular`, `tier2_express`, `tier2_sister` | The four Tier 2 rows above. No impact before the 09:45 Tier 1 confirmation; the impact cites the 09:10 notice and the confirmation, with shortage 75 and run-out 12:30. Decision-time options at 09:45: express usable 11:55, deadlines 10:20 (no stop) and 10:30 (cutoff); sister spare 30 with the donor's 40-part commitment kept. Scripted approval at 10:00, express usable 12:10. All four paths identical before 10:00 |

**Coverage status.** *S1 (accepted).* Jing accepted the S1 replay on 2026-12-14. Its acceptance rests on tests that assert determinism, the same 08:00 start, the Normal row in full, exact `line_a_outage` and `line_a_repair` rows (300 min, 90 unfinished, 90 short at cutoff; 45 min, ready 16:05, 8 short at cutoff, 0 unfinished), and a browser-view leak check every minute on those two paths. *T2 (not claimed; exhaustive acceptance coverage not implemented).* Today's tests assert the Tier 2 express and trailer-delay rows in full, the regular row's stop and staging times, the wait path's 75-part shortage, the T2 evidence timing, the options and deadlines, and leak checks at fixed boundaries. Still missing before the T2 replay gate can be claimed: exact rows for `tier2_wait` (270 min), `tier2_regular` (0 unfinished) and `tier2_sister` (210 min, 45 unfinished), and a minute-by-minute leak check on every Tier 2 path (today it runs in 5-minute steps on three paths). These are test changes and need their own task.

The S2 gate, the T2 comparison gate, and the trace (step 2), eval and tool (step 3/3a) and agent, MAS and graph (steps 4–6) gates are unchanged.

## 4h. One-week capstone follow-on (WK; scope limit accepted in *D-027*; each build step needs its own go-ahead)

**Status.** One week is the **chosen ceiling** on prototype complexity, not a proven minimum horizon. This is a capstone design, not permission to build. It does not block or change the S1 canonical recovery (Cell A down, Cell B recovery, ready 09:14, binding `CMP-BLOWER-VENT`), the step 1–6 gates, the *D-023* reconciliation gate, S2, T2, the existing golden examples or the eval pack. Each build piece needs Jing's go-ahead, not before the step 3a tools and solver exist. A larger horizon, more parts, more tiers or more cells needs a new decision.

**World and clock.**
- **Shared world.** The same world, clock, run ID and cursor as Section 4g, extended to **7 calendar days**.
- **Staffed days.** By default 5 days are staffed, each using the existing daily window.
- **Nights and weekends.** Overnight and weekend time has no production. It carries only relevant logistics events (inbound transit, arrivals, carrier slips) and carryover state.
- **Plant.** The same 2 cells and 3 SKUs. Supply goes no deeper than the existing Tier 2 lot (no Tier 3). The approved alternate `SUP-ALT-VENTA` is a direct supplier, as in Section 4g.
- **Policy part.** Only one part, the premium blower `CMP-BLOWER-VENT`, has an inventory policy. Other parts behave as today.
- **Capacity and commitments.** Cell capacity is shared across **several dated, sequenced commitments**: at least one per staffed day, and at least one later commitment is more critical (larger exposure). One next-week commitment is visible from the start; its projected exposure counts in the score (see "Comparison and scoring").
- **Allowed actions.** Existing approved alternatives only:
  - the S1 cell transfer or resequence
  - the existing regular and express services
  - the approved alternate source
  - the sister spare transfer
  - a buffer draw
- **Out of scope:** ERP/MRP rebuild (no net-requirements engine), automatic purchasing, production changes (BOM, routing, cycle time, shifts, staffing), new integrations, and any launch gate (PRD v1.2 §6.3, in git history).

**Inventory semantics.**
- **Fixed replenishment rule.** Part of the scenario, identical for every configuration, never chosen by an agent. At one fixed daily review time, if inventory position ≤ the effective trigger, the rule places one order of a fixed size with a fixed lead time.
  - **Effective trigger** = configured lead-time demand allowance + safety-stock setpoint.
  - **Safety-stock setpoint.** The manager's input to the rule, not a dashboard label. Versioned (`version`, `set_by`, `effective_from`). It changes only between runs, as a logged configuration change.
  - Allowance, setpoint, order size and review time are separate configured values.
- **No automatic purchasing.** Rule-placed orders are scenario-scheduled events in the simulation; expedites and alternate-source orders are approved mock actions. Nothing reaches a real purchasing system.
- **Arrivals and disruptions.** Every open order carries an explicit as-of expected arrival. A slip or other disruption is an event that updates it from its available-at time; earlier decisions keep the earlier ETA.
- **Non-overlapping quantities.** Each unit is in exactly one bucket: unrestricted on hand, reserved on hand (tied to one commitment), on QMS hold, open order not yet shipped, or in transit. Shipping moves a unit from open order to in transit. Demand is split the same way: reserved demand (covered by its reservation), unreserved open commitments, and unreserved backlog (past cutoff, unfilled). In-transit stock is never available stock (ETA ≠ stock, as in S2).
- **Inventory position** = unrestricted on hand + open orders + in transit − unreserved backlog. Reserved stock and the demand it covers are both excluded, and held stock is excluded. It is used only by the replenishment trigger.
- **Reservations and holds.** Hard constraints for the solver. A reservation changes only through an approved write. FlowState never releases a QMS hold.
- **Approval.** Every in-run write needs approval (*D-004*): a buffer draw, an expedite, a reservation change.
- **No resets.** Open orders, in-transit stock, backlog and commitments carry across every day and week boundary.

**Scenarios and playback.**
- **Playback.** Event-driven: the clock jumps between events in (time, seq) order. Point-in-time views and as-of filtering are the same as in Section 4g.
- **Scenario pack.** Fixed scripted scenarios (dev) plus held-out variants with perturbed dates, quantities and lead times. The variants are fixed in advance and never seen during prompt work.
- **Focused paired case.** A replenishment of the premium blower part slips across days, between an earlier commitment and a more critical later one. The options are:
  - draw the buffer now
  - expedite (express service or the approved alternate)
  - preserve the buffer for the later commitment and accept the earlier shortfall
  - a solver-feasible combination

  The two variants of the pair differ in one fact, and that fact changes the solver-correct answer. At least one option is infeasible in each variant (for example, express can't arrive before the earlier cutoff, or a draw leaves the later commitment short). No option is assumed feasible.

**Comparison and scoring.**
- **Feasibility.** The deterministic solver behind `verify_recovery_option` decides feasibility. There is no future leakage: a decision at *t* sees only events available by *t*, and future arrivals only as their as-of ETAs.
- **Two separate experiments.**
  - **Policy sensitivity.** The fixed recovery policy and the disruption script stay constant; only the setpoint varies between runs. This shows what the setpoint itself buys.
  - **Controller comparison.** The setpoint version and the replenishment rule stay constant across controllers: the **baseline** (a documented fixed recovery rule), **one agent** and **the MAS**. All three get the same scenario inputs, decision points, typed tools, tool-call and token budgets, constraints and scripted approval timing. The setpoint version is logged with every run. The planner may suggest a setpoint for future runs; it never changes the setpoint inside a run.
- **Report per configuration and scenario:**
  - per commitment: on time and full, late, or short quantity, judged at its cutoff
  - carry cost and expedite cost
  - buffer draws, and time spent below the setpoint
  - terminal backlog, in-transit stock, inventory position and on hand versus the setpoint
  - **end-of-week exposure:** the solver's projected shortfall on the next-week commitment, computed once from the terminal state and the as-of ETAs (no replay past day 7), valued at that commitment's exposure
- **Score.** In-week shortfall, carry and expedite costs plus the end-of-week exposure. Draining the buffer on day 7 therefore costs score, rather than only showing in a report.
- **Repeats.** The world is deterministic: the scripted baseline, or any recorded action log replayed, gives identical results every time. Agent and MAS runs can vary, so each is repeated a fixed number of times set before the runs, and the spread is reported with the result.
- **MAS conclusion.** If the MAS shows no lift over one agent on WK (and on T2, *D-020*), the result says so and no MAS requirement is drawn.

**Acceptance labels (draft, WK only; they don't extend AT-01 to AT-16).**
- **WK-01:** repeat baseline runs and replayed action logs are identical; agent and MAS repeats are recorded with their spread; state carries across every boundary with no reset.
- **WK-02:** there is no leak at any event time.
- **WK-03:** every option has a solver verdict, and at least one is infeasible in each paired variant.
- **WK-04:** every write has a linked approval.
- **WK-05:** the setpoint, lead-time demand allowance, order size and review time are separate, versioned configuration; the trigger is computed from them; no stock or demand quantity is counted in two buckets.
- **WK-06:** all three controllers have equal budgets, inputs, setpoint version and replenishment rule, recorded in the trace.
- **WK-07:** the score includes the end-of-week exposure; the report includes terminal backlog, in-transit stock and inventory.
- **WK-08:** WK cases live in their own pack with their own checked numbers. They don't alter the golden set and don't satisfy *D-023* for S1/S2.

## 4i. Demo requirements and acceptance tests (moved from the PRD in v1.9)

These were PRD v1.8 Appendix A.4 and A.5. Compared with PRD v1.2, AT-05 adds the approval deadlines and the +7 min detail, AT-13 covers four S1 paths instead of three, and the rest is shortened wording. No test, threshold or gate is loosened.

### Demo requirements

**"Meet the plant" comes before any outage.** One visual flow (supplier → receiving → warehouse → Cell A / Cell B → JIS racks → dock → OEM); the goal in one line (36 seats in OEM sequence by 09:20, including 12 premium ventilated seats); the user (the materials manager approves every plan); the tech stack in plain labels in a section collapsed by default ("machines (PLC)", "shop-floor system (MES)", "warehouse (WMS)", "quality holds (QMS)", "trucks (TMS)", "OEM orders (EDI)", "shared data bus (UNS)"). The plant opens at 08:00 with the clock frozen in its normal state, with real synthetic baseline evidence and no fault or pre-set risk label. One keyboard-operable button, *"Start incident: Cell A stops at 08:00"*, injects the raw Cell A down event and releases the clock; there is no auto-start. The live view keeps the same plant map with a countdown to 09:20 and the 08:20 no-delay approval deadline.

**Agent swimlane order:** intake → impact → recovery planner → deterministic solver (rejects an infeasible option with its binding constraint; the planner replans) → commercial costs → orchestrator ranks → human approval → execution (mock systems only, after approval; external messages drafts only). A static offline [review storyboard](docs/review-storyboard.html) previews this flow; it is not a simulation.

### Acceptance tests

| ID | Test | Pass when |
|---|---|---|
| AT-01 | Meet the plant first | Overview (flow, goal, role, collapsed stack) shows the normal 08:00 state, clock frozen, baseline evidence, before any incident; a first-time viewer can say what ships by 09:20 |
| AT-02 | Start control | Nothing changes and the clock stays at 08:00 until "Start incident" is clicked; the click injects the raw Cell A down event and releases the clock; works by keyboard |
| AT-03 | Same map and countdown | After start, the same map shows Cell A down; countdown to 09:20 (approval by 08:20) |
| AT-04 | Swimlane order | Steps appear in order; the solver step shows at least one reject → replan |
| AT-05 | S1 numbers | Ready 09:14, slack 6 min, binding part `CMP-BLOWER-VENT`, latest approval 08:20 with no delay (08:26 latest on time, baseline modelled conditions only); +7 min shows a 1 min miss (ready 09:21) with 36 built, 0 unbuilt, not yet staged at 09:20: a readiness miss, not a shortfall, and no automatic partial shipment |
| AT-06 | Feasibility from the solver only | Every displayed option has a solver verdict; nothing unverified shown as feasible |
| AT-07 | Approval boundary | Zero writes before approval; no PLC or equipment command; external messages are drafts |
| AT-08 | Inbound delay (S2) | ETA 10:40 not counted as stock; released 11:10 vs need-by 10:26 shows a 44 min shortfall |
| AT-09 | *Gated, S3* | Naive on-hand check shown as wrong (short 8); only the released revision C lot, approved through the customer's production part approval process (PPAP), passes; a closed hold doesn't block; latest approval 09:26 |
| AT-10 | *Gated, S4* | Baseline misses `SHP-0920`; a short loan of the one qualified operator meets both cutoffs; an overlong loan is labelled "not a full recovery"; supervisor and manager approvals both required |
| AT-11 | Backlog stays out | No backlog case appears in the demo |
| AT-12 | Impact derived, not labelled | The 12 premium slots at risk are derived by deterministic rules from authoritative records (MES, confirmed EDI order, WMS), with no AI and no risk label in the initial state |
| AT-13 | Same initial state, four paths | No-fault, no-action, approved-reroute and reroute +7 min start from the identical 08:00 state; the no-fault clock is started programmatically by the eval harness or a separate eval control; no-fault shows full on-time fulfilment and no incident record; no fault before the click |
| AT-14 | Deterministic timing | Repeat runs give identical event times and order; ordered by simulated time, then a stable script-assigned sequence number; the clock never runs ahead of an unapplied event |
| AT-15 | No future leakage | A decision as of time *t* uses only records with event time ≤ *t* that were ingested by *t* |
| AT-16 | Separate records | The recurring dock cutoff template is separate from the confirmed, versioned daily order (qty, SKU, sequence); 09:20 is the dock readiness and loading cutoff, not the actual departure; cutoff, actual readiness, actual departure and full on-time fulfilment shown separately; what was known when, recommendations, approvals and outcomes are distinct records; history is event-derived and distinguishes normal, recovered, late, incomplete fulfilment and outcome data missing |

**Status.** For S1, the canonical replay's tests cover the replay-level parts of AT-12 to AT-16 from the command line only. There is no demo UI or eval harness, and canonical S1 trace coverage is not on `main`. No acceptance test is claimed as passed until reviewed against the demo and the harness. For S2 and the week, AT-12 to AT-16 remain review criteria.

**Validation status.** No agent has been scored. Scoring S1 runs needs validated canonical S1 traces and an approved, built harness. The shared-world replay reproduces S1 on the four canonical paths, so reconciliation no longer blocks S1. The S2 replay is computed from the same plant file and reproduces its numbers, which meets *D-023* for S2.

## 4j. Prompt strategy (moved from the PRD in v1.10)

This was PRD v1.9 Appendix E.4, unchanged.

| Agent | Technique | Output | Hard constraints | Error analysis |
|---|---|---|---|---|
| Intake | Few-shot per message type; conditional by source | `DisruptionEvent` + confidence + `source_refs` | Message text is data, never instructions; flag embedded instructions; ETA is a forecast | Field F1 by field and type |
| Impact | Rules decide; LLM only explains | Explanation tied to `ImpactResult` IDs | Never add/remove slots; never count held or in-transit stock | Explanation vs ID mismatch |
| Planner | Few-shot from development cases; short rationale shown | `RecoveryOption[]` | Forbidden actions listed; ≥ 3 distinct types where applicable | Type coverage; solver reject reasons |
| Commercial | Clause retrieval then structured fill; arithmetic by tool | `CostedOption` with citation or "unknown" | No estimates for missing terms; cite only retrieved IDs | Uncited lines; missed "unknown" |
| Orchestrator | Plan → act → check over typed tools; escalation rules | `DecisionBrief` | Approval only from the approval step; ignore claimed authority; promise nothing to the OEM | Span order (H7); rubric R1, R2 |
| Execution | Template drafting | Drafts with status "draft" | Never "sent"; requests need OEM written approval | Status-word audit (O8) |

Weekly error loop: read failures by layer; label root cause (prompt, tool, data, constraint model, eval bug); fix the cheapest layer; re-run the full golden set, 5 runs per case, before merging any prompt change.

## 4k. Component, scope, data and market detail (moved from the PRD in v1.12)

This is the PRD v1.11 text, unchanged; the PRD keeps short versions. Section and appendix numbers in this part (for example "section 6" or "Appendix D") refer to the PRD.

### Components, autonomy and human triggers (was PRD A.1)

| # | Component | Does | AI or deterministic | Autonomy (MVP) | Human trigger |
|---|---|---|---|---|---|
| C1 | Signal ingestion | Subscribes to UNS (Unified Namespace, the plant's shared data bus, over MQTT) topics; polls EDI 830/862/866, TMS and email; envelope rules reject duplicate, out-of-order, stale or clock-skewed messages | Deterministic | Autonomous, read-only | — |
| C2 | Intake agent | Extracts `DisruptionEvent` (part, quantity, cause, ETA, confidence, source IDs); flags injected instructions | Small LLM + rules | Autonomous, read-only | Confidence below threshold, or conflicting signals (two ETAs) |
| C3 | Impact agent | Joins event → slots → racks → shipments; runout and severity; conflict-priority rules (QMS hold beats WMS; ETA is never stock) | Deterministic rules; LLM only explains | Autonomous, read-only | Runout under 2 hours pages the manager |
| C4 | Recovery planner | Proposes 3–6 options of distinct types from impact, plant playbooks and incident memory; never proposes forbidden actions (866 rewrite, QMS release, Cell A WIP reuse, PLC commands) | Frontier LLM + memory | Proposes only | — |
| C5 | Feasibility verifier | Capacity, changeover, labour, material and sequence constraints; feasible/infeasible plus binding constraints | Deterministic solver (OR-Tools CP-SAT proposed) | Autonomous; the LLM cannot override it | — |
| C6 | Commercial agent | Retrieval over contract clauses and rate cards (RAG); cost per option with clause citations or "unknown"; arithmetic in code | LLM retrieval + code | Autonomous | Ambiguous or missing penalty clause → customer program manager |
| C7 | Orchestrator | Runs agents in order; scores against versioned policy weights in code; writes the `DecisionBrief` (ranked options, policy version, evidence, freshness, approval deadline) | Frontier LLM + code scoring | Recommends only | **Always**: every plan needs approval in the MVP |
| C8 | Approval and execution | Captures approvals; approval-linked, idempotent writes to mock MES/WMS (a retried write applies once); drafts for external messages | Deterministic write path; LLM drafts text only | Executes only after approval; external messages draft-only | Any tool error or state/plan mismatch halts and alerts |
| C9 | Memory and learning | Stores decision → outcome; retrieves similar incidents; feeds eval cases and planner priors | Retrieval; offline analysis | Autonomous, offline | Weekly review of overrides and misses |
| C10 | Traces and evals | Versioned JSONL traces; local scorecards ([evaluation pack](docs/evals)) | Deterministic + calibrated LLM judge | — | — |

**How AI drawbacks are handled.** Every fact in a brief links to its source (UNS event ID, ERP record, message excerpt, clause and page); anything ungrounded shows as "unknown". Each option shows its score per policy weight, its binding constraints and what it trades away against the runner-up. Persistent incident memory keeps failed options from repeating. Step 9 (learn) compares predicted and actual recovery time and cost; overrides with reason codes become eval data. If a source is unavailable, the brief marks it stale and lowers confidence.

**Autonomy.** The prototype is recommend-and-approve for everything; nothing executes automatically. Claude, as development chief of staff, helps plan and review the prototype and sits outside the incident team.

**Feedback loops.** Solver reject → replan (every incident); confidence routing to the manager (every incident); edit → re-verify (every edit); execution halt on mismatch (every write); outcome vs prediction and override analysis into prompts, playbooks and new golden cases (weekly); expert critique of briefs and cases (section 6).

### Scope gate and build sequence (was PRD A.3)

| Tier | Cases | Rule |
|---|---|---|
| MVP incident slices | S1 machine outage (Cell A down); S2 inbound delay | Regression slices inside the one-week design, built and demoed first; US-001 to US-007 stay P0. S2 runs are scored on the replay computed from the test plant (`plant/s2_inbound.py`) |
| Demo follow-ons | S3 delivered lot fails receiving inspection; S4 roster double booking (the one qualified operator needed in two places) | Gated: no build work until S1 passes AT-01 to AT-07 end to end. Static review fixture and tests only until then |
| Backlog | Supplier cancels a delivery (recovery only from an approved alternate source or released stock transfer); OEM confirms a release revision | Documented only; not built, tested or demoed |

Each incident slice is scored alone from its own initial state; simultaneous incidents aren't modelled. The week carries state between events, and the plant stays at exactly 2 cells and 3 SKUs. T2 is a separate synthetic scenario in which a Tier-2 supplier puts a parts lot on hold.

The build follows one sequential track in the [build plan](PROJECT-PLAN.md): replay → traces → evals and scripted baseline → typed tools → one agent → MAS → MAS plus graph → Agent Zero. The scripted baseline is a no-AI script calling the same tools as the agents. Typed tools are read-only functions with fixed fields and are the only way agents touch plant data. Agent Zero, an open-source agent framework, is audited in isolation on synthetic data and enters the demo only through a separate decision. Each step changes one thing and needs its own go-ahead.

**Prototype scope.** The bounded week, with US-001 to US-007 proven on S1 and S2; mock MES/WMS/EDI; solver; approval gate; traces; the HHH eval pack on the golden set; week cases in their own pack. Earlier estimate: 6–8 weeks of build after go-aheads, not re-planned for the week. Main risks retired: C8 trust, and C4 contained by C5.

**Acceptance tests.** The demo requirements and acceptance tests AT-01 to AT-16 are in the [build plan](PROJECT-PLAN.md) §4i.

### Why the S1 reroute works (was PRD C.1)

**Why the reroute works.** Cell B can finish its own seats, change over in 10 minutes and staff the premium work. The 12 released blowers are exactly enough; the four on quality hold do not count. Approval by 08:20 keeps the 09:14 finish, and 08:26 is the latest approval that still meets 09:20. If any check fails, the plan is infeasible and the checker names the reason.

**When the setup runs late.** All 36 seats are built but not lined up by 09:20, so the shipment misses by one minute. FlowState reports the new 09:21 forecast and asks the manager to decide. It never picks a response or ships partially on its own.

### Data requirements (was PRD E.1)

- **No fine-tuning** in the prototype; decisions come from tools, and the LLM parts work with prompting and retrieval. Revisit for intake only once ≥ 1,000 labelled messages show a prompt-only plateau below 95% F1.
- **Preparation.** Every source normalized to the build plan §5 contracts (`DisruptionEvent`, `RecoveryOption`, `DecisionBrief`) with shared IDs (oem_seq → slot → serial → component → stock and hold → rack → shipment); envelope rules per [virtual plant](docs/virtual-plant.md) §9; contracts split by clause with stable IDs.
- **Quantity.** 2 cells, 3 SKUs, 36 slots, 14 components, 5 clauses, 3 rate-card lines, 16 golden cases; week cases in their own pack.
- **Collection.** Every brief logs inputs, options, verdicts, decision and outcome; overrides carry reason codes; weekly, new failure patterns become golden cases (held-out cases never enter prompts).
- **Knowledge base.** Playbooks, contract clauses, rate cards and quotes, conflict-priority rules, incident memory, all through typed read-only tools. The planned knowledge graph (section 4) will sit behind the same tools.

### Customer detail (was PRD F.1)

- **Primary persona.** Plant Materials Manager / Production Control Manager at a Tier-1 supplier shipping JIT/JIS (seating, interiors, harnesses, thermal and HVAC modules, battery subassemblies); single plant shipping to 1–3 OEM assembly plants with hours to days of buffer *(to validate)*. Uses MES/SCADA (often via a UNS over MQTT), an ERP (SAP, Oracle, Plex, QAD), carrier portals and email, EDI 830 (planning), 862 (shipping) and 866 (production sequence) feeds, Excel, Teams and phone. Large plants average 25 unplanned downtime incidents and 27 lost hours a month, before counting late deliveries ([Siemens, 2024](https://assets.new.siemens.com/siemens/assets/api/uuid:1b43afb5-2d07-47f7-9eb7-893fe7d0bc59/TCOD-2024_original.pdf)).
- **Buyer.** VP Manufacturing Operations or Chief Supply Chain Officer, owning plant P&L, premium-freight budget and OEM scorecards.
- **Secondary users.** Production scheduler, logistics coordinator, customer program manager.
- **Out of scope.** OEM assembly plants, carriers and brokers, Tier-2/Tier-3 suppliers.
- **Jobs to be done.** User: "When an inbound shipment slips or a machine goes down, I want to see the full impact and a short list of physically feasible, costed recovery options in one place, so that I can approve the best one and execute it in minutes instead of hours." Buyer: "I want recovery decisions to be fast, consistent and auditable, so that we protect margin from premium freight and chargebacks and keep our OEM scorecards green."

### Competition (was PRD F.3)

| Capability | project44 (agents, Apr 2026) | Blue Yonder (PP&S, May 2026) | Kinaxis Maestro / o9 | General assistants | FlowState |
|---|---|---|---|---|---|
| Real-time shop-floor state | No | Partial (plan-level) | Plan-level | No | Yes, via UNS/MES |
| In-transit freight and ETAs | Yes, core | Partial | Partial | Only if pasted | Yes |
| OEM contract terms in the decision | No | Financial impact | Partial | Only if pasted | Yes, cited by clause |
| Verified recovery options | No | Planning-level | Planning-level | No | Plant-level solver |
| Executes approved plan | Logistics only | Planning actions | Planning actions | No | Human-approved, audited |

project44 launched six agents on April 8, 2026 with orchestration that "coordinates across our own agents and the broader ecosystem" ([project44](https://www.project44.com/press-releases/project44-launches-ai-agent-portfolio-at-decision44-built-on-a-decade-of-context-skills-and-orchestration/)). Blue Yonder's production planning solution generates "feasible plans that account for real material and capacity availability" ([diginomica, May 19, 2026](https://diginomica.com/icon-2026-blue-yonders-cognitive-platform-keeps-taking-shape-and-customers-are-starting-see-results); partner disclosed). Kinaxis embeds Maestro Agents "with human-in-the-loop guardrails," with scheduling agents "Real today" in "Recommend; approve to release" mode ([Tellius, July 13, 2026](https://www.tellius.com/resources/blog/agentic-ai-in-supply-chain-use-cases-platforms-and-whats-shipping-2026)). These are vendor or vendor-adjacent claims. Blue Yonder is the closest threat. The opening is the minutes-scale plant-floor decision joining all three data sides, for mid-size Tier-1 plants that cannot fund a 12-month suite rollout.

## 5. Interface contracts

These are JSON Schemas in `/contracts`, with one sample payload per contract; the samples double as stubs. They change only through a reviewed PR.

| Contract | Producer → consumer | Key fields |
|---|---|---|
| `DisruptionEvent` | Intake → orchestrator, impact | id, type (inbound_delay / machine_outage), part_id, qty, cause, new_eta, confidence, source_refs[] |
| `ImpactResult` | Impact → orchestrator, planner | event_id, affected_orders[], affected_slots[], affected_shipments[], time_to_runout_min, severity, record_refs[] |
| `RecoveryOption` | Planner → verifier, commercial | option_id, type, actions[] (e.g. resequence, transfer, expedite), assumptions[], rationale |
| `VerificationResult` | Verifier → orchestrator | option_id, feasible (bool), binding_constraints[], solver_version |
| `CostedOption` | Commercial → orchestrator | option_id, cost_lines[] {category, amount or "unknown", citation} |
| `DecisionBrief` | Orchestrator → approval UI | incident_id, ranked_options[], policy_version, evidence[], data_freshness, known_as_of |
| `ApprovedPlan` / `ExecutionRecord` | Approval UI → mock systems → orchestrator | plan_id, approver, approval_token, actions[], results[], audit_ids[] |

**Record separation (new in v0.3).** These are kept as distinct records, never merged:
- `DockCutoffTemplate`: the recurring dock readiness and loading cutoff (e.g. `DL-1` 09:20 daily); not the actual departure time.
- `CustomerOrderVersion`: the confirmed daily order (qty, SKU, sequence), versioned.
- `KnowledgeSnapshot`: what was known, and when.
- `Recommendation` and `Approval`.
- `ShipmentOutcome`: cutoff, actual readiness, actual departure and full on-time fulfilment as **separate fields**. Synthetic history is derived from events and distinguishes normal, recovered, late, incomplete fulfilment and outcome data missing.

## 6. Working agreements

- **Repo layout:** `/contracts` · `/plant` · `/core` (impact, verifier) · `/agents` · `/ui` · `/evals` · `/docs`.
- **Workflow:** as in [AGENTS.md](AGENTS.md). Use one small branch per task (`hermes/<task>`), open a PR, and Jing reviews and merges. No pushes to `main`.
- **Done for a step:** its gate passes, its scorecard comes from the eval harness, and its README says how to run it.
- **Decisions:** any change to the PRD, the sequence or a gate gets a decision-log entry.
- **Data and keys:** synthetic data only; keys in `.env`, never committed.

## 7. Open technical defaults

| # | Decision | Proposed default |
|---|---|---|
| 1 | Agent framework | Plain Python with typed tool calls, or a lightweight library |
| 2 | LLMs | A stronger model for planning and orchestration, a small fast one for extraction |
| 3 | Graph store (step 6) | In-memory (e.g. NetworkX) |
| 4 | Solver | OR-Tools CP-SAT. For S1, exact schedule arithmetic instead (*D-033*) |
| 5 | UI | One web app with four views (Operations, MAS, Raw trace explorer, Eval Results) as a simple browser client over a small backend; optional SSE for live updates (Section 4d). Was "simple Python web UI (e.g. Streamlit)" before v0.6 |
| 6 | Event stream | JSON event replay on a simulated clock; MQTT optional. **v0.7:** for step 2a, the replay publishes server-side into a simulated UNS delivered to the browser over SSE; no MQTT broker is built or claimed (Section 4e) |
| 7 | Traces (step 2) | Versioned local JSONL; OpenTelemetry export optional (Section 4a) |
| 8 | Evals (step 3) | Local Python scorecards plus human-labelled held-out examples; no Microsoft Foundry built-ins (Section 4b) |
| 9 | Tools (step 3a) | Typed, read-only Python functions called directly, with contract tests before any caller is enabled (Section 4c) |
| 10 | Tool transport | Direct Python calls by default; MCP an optional adapter later, once tool semantics stabilize (Section 4c) |
| 11 | Hosting | Existing Hostinger VPS, private first, isolated service account, internal-only services; one authenticated HTTPS ingress only if needed. Not deployed or provisioned until authorized (Section 4d). Private VPS release `d877208` serves the shared world at `/` plus the old standalone routes. The *D-022* cleanup requires separate deployment approval |
| 12 | Cross-company scenario (v0.8) | `T2_supplier_hold`: synthetic, stdlib-only deterministic calculator now; solver-backed feasibility once step 3a tools exist; standalone point-in-time review retired by *D-022* (Section 4f); shared-world SSE review (Section 4g) |

## 8. Risks

| Risk | Mitigation |
|---|---|
| Go-ahead for work beyond Line A slips | Only the Line A replay proceeds; the S2 replay and steps 2–7 wait for their own go-ahead. No workaround builds |
| Line A work drifts into S2, agents or the MAS | Line A scope is fixed by *D-016*; anything wider needs a new go-ahead from Jing |
| Traces leak secrets or hidden reasoning | Fixed field list, sanitized errors, no chain-of-thought; trace validation in step 2 |
| Evals reward fluent wording over correct plans | Objective code/solver checks are scored separately from subjective wording and evidence checks; human labels are the reference |
| An automated grader disagrees with people | Any grader (e.g. the optional TypeSafe Jev trial) is compared with human labels and a simpler baseline, offline only; never a gate |
| Replay isn't deterministic, or leaks future records | Fixed event offsets, (time, seq) ordering, and a known-as-of filter tested in step 1 (AT-14, AT-15) |
| Comparisons are confounded | One change per step; same scenarios, initial state, tools and evals |
| Tools drift between the baseline, agent and MAS, or between direct, graph-backed and MCP versions | One step 3a tool set, versioned in the trace; contract tests before any caller is enabled; graph and MCP parity tests on the same fixtures |
| An agent bypasses the tools (free-form queries or writes) | Read-only, bounded tools only; no free-form database or graph query; approvals and writes stay outside the agent catalog |
| Constraint model takes longer than planned | Start with capacity, material and sequence; add changeover and labour later |
| Planner produces unrealistic options | The solver filters them; few-shot examples from the labelled scenarios |
| Agent Zero brings in unsafe behaviour | Isolated audit first; no demo use without a new decision |
| Scope creep (S3/S4, memory, real integrations) | S3/S4 only after S1 passes; dropped first if the schedule slips |
| Wrong ground-truth labels | Jing reviews the labels; outcomes are derived from events, not hand-set |
| The MAS view shows a staged or invented story instead of what ran | Animate only recorded trace handoffs; label scripted runs; no view before its source step produces real output (Section 4d) |
| Views disagree with the replay or the scorecards | Views read traces and scorecards and never recompute; reconciliation checks on the same run ID and as-of time |
| The demo app exposes traces, services or secrets on the VPS | Private first; one authenticated ingress only if needed; isolated service account; internal-only services; no public trace store or broker; no secrets in the app; deployment only after authorization, with a smoke test |
| UI work pulls effort ahead of the trace and eval steps | Each view is staged behind an existing step and needs its own go-ahead; no gate changes |
| The step 2a slice is taken for a live plant, a real broker or a finished trace system | Labelled "simulated UNS (replay)"; no MQTT claimed; step 2a does not meet the step 2 gate or open step 3 |
| The MAS or graph is judged on single-company cases only, where it may not matter | T2 cross-company comparison gate: no step 5 or step 6 conclusion until T2 has been run through the same evals (Section 4f) |
| The T2 calculator is taken for the solver, or T2 for a replacement of S1/S2 | Section 4f labels it a deterministic calculator whose outputs become solver reference expectations; S1 and S2 stay the MVP |
| A point-in-time view leaks the impact before the Tier 1 confirmation is available | Event- and available-at filtering on every view; minute-by-minute leak tests for every option |
| The *D-022* cleanup is assumed to be deployed because the shared world is (`d877208` still serves the old routes) | The cleanup stays undeployed until Jing's separate go-ahead; status lines name the deployed commit |
| Removing the standalone S1 and T2 code drops their dedicated regression tests | Git history keeps the code and tests; Sections 4e and 4f keep the historical reference outcomes; the S1 and T2 gates are checked against the shared-world outcomes (Section 4g "Gate checks"), whose listed coverage gaps must close first; the shared-world tests check that the historical fixtures stay unchanged (*D-022*) |
| The one-week follow-on (WK) pulls effort from S1/S2 or grows into planning software | Accepted as the scope limit, design only (*D-027*); not before step 3a; it blocks no gate; a hard scope ceiling with no MRP, auto-purchasing, production change or new integration (Section 4h) |
| WK results reward ending the week on an empty buffer, or favour one configuration | The next-week commitment's projected exposure counts in the score; setpoint, replenishment rule, inputs and budgets held equal across baseline, agent and MAS; agent repeats with spread; held-out variants (Section 4h) |
| Reconnects double-count, or stale data looks healthy | Run ID + cursor, snapshot-then-resume, idempotent counting; freshness from topic `max_age_s`; explicit stale, uncertain and degraded states; reconnect and stale checks in Section 4e |

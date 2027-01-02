# FlowState MVP: Build Plan

**Version:** v1.0 · **Date:** 2027-01-01 · **Based on:** [PRD.md](PRD.md) v1.13 (final) · **Earlier versions:** [docs/build-plan-history.md](docs/build-plan-history.md)

**Where things stand**

- **Built, S1 and S2:** the replays, traces, read-only tools, no-AI script and scorer. Jing signed off the S1 traces (*D-032*). Steps 3 and 3a and the S2 replay await review.
- **Main finding:** S1 and S2 cannot show whether agents beat rules. The script already recovers the one disruption that can be recovered ([scorecard](evals/results/baseline.md)).
- **Next:** step 3b part 1, the one-week spec on paper (*D-034*). It needs Jing's go-ahead.
- **Open question for Jing:** the demo criteria in Section 1 say S2 ends in an approved plan, but no plan can meet the S2 cutoff. S2 can only end in a person's decision, such as asking the OEM for a short hold.
- **Not built:** the week, any agent, the knowledge graph, the AI judge and the four-view demo app.
- **Deployment:** the private VPS runs commit `d877208`: the shared world at `/` plus the old `/line-a` and `/tier2` routes. None of the later work is deployed, and deploying needs Jing's separate approval.

---

## 1. Goal

Build a demo of the PRD's MVP loop on synthetic data:

> **Disruption detected → blast radius traced → recovery options generated → feasibility checked by a solver → options costed with citations → ranked decision brief → human approves → plan executed into mock systems → outcome logged.**

**The question this prototype answers:** does a team of agents make better recovery decisions than one agent or a fixed script, when all three get the same facts, tools and rules?

**North Star: successful recovery rate** (*D-029*). The share of disruptions where the approved plan runs without re-planning and meets every shipment cutoff that could still be met. PRD Appendix B.1 sets the measures beneath it:

- **Primary:** shipments on time and in full, recovery cost, and projected shortfall on next week's visible commitment.
- **Guardrails, all 0:** writes without human approval, citations to records that don't exist, and plans marked feasible without the checker.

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

One track, in order. Each step starts only when the previous gate passes and Jing approves it. Each comparison changes **one thing** and reuses the same scenarios, starting state, tools, traces and evals. Step numbers are kept from earlier versions because other documents use them; the week is inserted as **step 3b** (*D-034*). There is no fixed demo date, so gates set the pace.

| Step | What | Status (2027-01-01) | Gate to the next step |
|---|---|---|---|
| **0** | **Review gate.** Storyboard and virtual plant. | Done (*D-016*). | — |
| **1** | **Replayable simulation** of the 2-cell, 3-SKU plant from the normal 08:00 state. S1: `plant/shared_world.py`. S2: `plant/s2_inbound.py`. | **S1 accepted** (2026-12-14; PRD paths 2027-01-01). **S2 built**, pending Jing's review. | Replays repeat identically, show no fact early, and reproduce the virtual plant's S1 and S2 numbers. |
| **2** | **Trace system** (Section 4a). Every run writes a versioned local JSONL trace, and scores come only from traces. | **S1 signed off** (*D-032*), in `plant/s1_trace.py`. Controller runs on S1 and S2 are traced by `core/runner.py`. Hermes: do not continue `hermes/reconciled-s1-traces`. | Complete, valid traces that match on repeat. A missing field or an unlinked write fails. |
| **3** | **Eval harness and no-AI script** (Section 4b). One command scores every case. | **Built for S1 and S2**, pending Jing's review. | Script scorecard recorded for S1 and S2. |
| **3a** | **Typed, read-only tools** (Section 4c), including the rules checker. | **Built for S1 and S2**, pending Jing's review. | Every tool passes its contract tests, and the script uses only these tools. |
| **3b** | **The simulated week, run by the script** (below and Section 4h). | **Next.** Not started. | The week gate below. |
| **4** | **One agent** with the same tools, first on S1 and S2, then on the week. The first step that costs money. | Planned. | Same evals run and compared with the script. |
| **5** | **Agent team** (*D-008*): intake → impact → planner → checker → commercial → orchestrator → human approval → execution. Same tools and cases as step 4. | Planned. | AT-01 to AT-08 pass. T2 has been run by every approach compared (*D-020*). **The team is kept only if it beats one agent, including on the week and T2.** |
| **6** | **Team plus knowledge graph.** The only change is a graph behind the same read-only tools. | Planned. | Compared with step 5 on the same evals, T2 included. Graph-backed tools pass the same contract tests. |
| **T2** | **Tier 2 supplier-hold scenario** (Sections 4f and 4g): a cross-company case. | Replay built in the shared world. Not yet scored by the harness. | Opens no step. No conclusion about step 5 or 6 until T2 has been scored. |
| **Later** | **Optional, outside the sequence:** an isolated audit of Agent Zero, an outside agent framework (synthetic data, no secrets, no repo or network writes), and an MCP adapter over the read-only tools. | Not planned. | Agent Zero enters the demo only through a new decision. |

**Fixed in every step:** the checker decides feasibility, not the LLM (*D-004*). A person approves every write. External messages are drafts only. There are no PLC or equipment commands. Every run writes a trace. The script, the single agent and the team use the same tools and evals; no agent gets a tool that writes.

### Step 3b: the simulated week

**Why before agents.** The PRD's main test is a week, because an early choice changes later options. Building it first means money is spent on agents only once there is a test they could win or lose.

Each part needs its own go-ahead and review.

| Part | What | Done when |
|---|---|---|
| **1. Spec on paper** | A day-by-day calendar: starting stock, commitments, deliveries, and the blower dilemma in two variants. First settle which plant the week uses (*D-035*, proposed). | Every number is checked by hand, and Jing approves the spec. |
| **2. Simulator** | Seven days on one clock with no overnight reset. | WK-01 for the script, WK-02 and WK-05 pass. |
| **3. Tools and checker** | Extend the tools to several days. Reopen *D-033*: keep exact arithmetic or add OR-Tools. This also settles PRD Appendix E.2, which names OR-Tools. | Contract tests, WK-03 and WK-04 pass. |
| **4. Script and scorecard** | The script's documented rule for the week, scored on service, cost and next-week risk. Held-back variants are fixed before anyone tunes a controller. | The week gate below passes. |

**Week gate (opens step 4).**

- WK-01 to WK-05 and WK-07 pass (Section 4h). WK-06 applies once there is a second controller, and WK-08 is a standing rule.
- **Headroom check (new).** Compare the script with the best plan the checker can find, on every variant. If the script is already as good on all of them, the week cannot show a difference: fix it before paying for agents.
- The script must be a fair opponent. It is never weakened to create headroom.

### Before step 4

- **Model and budget.** Jing chooses the model (*D-025* is still proposed), puts an API key in a local `.env` that is never committed, and sets a spending limit. Run each case once, report the real cost, then run the repeats.
- **Varied wording.** Add carrier messages in different phrasings as new development cases. The script understands only set phrases, and the current cases barely test this.
- **Expert labels.** H5 and the wording of H6 and S9 stay unscored until experts label examples and the AI judge is calibrated. This can run alongside step 3b.

### Other cases

S3 (delivered lot fails receiving) and S4 (roster double booking) are follow-ons, built only after S1 passes AT-01 to AT-07, and the first thing dropped if time runs short. The backlog cases (supplier cancellation, OEM-confirmed release revision) are written down only (*D-014*). The larger plant-data target (about 30 parts, 2 OEMs, 20+ seeded variants, about 40 messages) is a later eval extension with its own review.

## 4. Demo initial state and replay rules

Details are in [docs/virtual-plant.md](docs/virtual-plant.md) §6a and the acceptance tests in Section 4i.

- **Normal state first.** The demo opens at **08:00, with the clock frozen**, showing the plant running normally. Both cells are running, the confirmed order is shown, and the history panel shows real synthetic evidence (event-derived, not hand-labelled). Nothing is marked at risk.
- **Explicit start.** The presenter clicks **"Start incident"**. That injects the raw Cell A down event (PLC `DOWN`, nutrunner fault) at 08:00 and releases the clock. No fault exists before the click.
- **Impact is derived, not labelled.** The 12 premium slots on `SHP-0920` are found by deterministic rules over the authoritative records (MES slots, the confirmed EDI order, WMS racks), not by AI and not from a risk flag already in the data.
- **No-fault eval run.** The eval harness starts the no-fault run's clock programmatically (or through a separate eval control). It does not depend on leaving the demo on its frozen 08:00 screen.
- **Determinism.** Event times are fixed offsets in the scenario script. Events are ordered by simulated time, then a stable, script-assigned sequence number as tie-breaker. A view or agent deciding as of time *t* sees only records whose event time is ≤ *t* and that were available (ingested) by *t* (no future leakage).
- **Status.** The replays reproduce the virtual-plant §6a outcomes for S1 and S2. The demo screens described here are not built.

## 4a. Trace system (step 2; S1 signed off)

**PRD S1 (2027-01-01, *D-032*; signed off by Jing 2027-01-01).** The same tool now traces `s1_normal`, `s1_no_action`, `s1_reroute` and `s1_reroute_late`. They use schema `s1-trace/0.2.0`: one outcome per shipment, a `human_decision_open` flag, approvals that must match an offered feasible plan, and one linked action for kitting and for each rerouted run. Tests are in `plant/tests/test_s1_prd_trace.py`. The earlier Line A runs stay on `s1-trace/0.1.0` as regression checks; their design notes are in the [history file](docs/build-plan-history.md). Runs by a controller use `flowstate-run/0.2.0` (Section 4b).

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

**MCP (optional, later).** MCP is a planned **optional transport adapter**, added only after the tool semantics stabilize. If compatible, it would first be tried in the optional Agent Zero audit (Section 3, Later). Until then, **direct Python calls remain the default**.
- **Adapter parity.** Over MCP, each tool gives the same outputs as the direct call on the same synthetic fixtures, `as_of` and trace context.
- **Limits.** Read-only tools only; no credentials passed through the adapter; no writes or approvals.
- **No runtime work approved.** The adapter, like the rest of this section, is planned only and needs its own go-ahead.

## 4d. Demo app and visualization (planned, not implemented)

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

## 4e. First private browser review (historical)

Retired by *D-022*. The full text is in the [history file](docs/build-plan-history.md). The runnable browser preview is the shared world (Section 4g).

## 4f. Tier 2 supplier-lot hold: cross-company comparison scenario (T2)

**Why.** S1 and S2 each happen inside one company, where the facts are already in the plant's own records. In a Tier 2 hold, the facts that matter come from **another company**, arrive at **different times**, and must be **linked** before anyone knows the local impact. That chain of evidence is where a multi-agent system or a knowledge graph might add value. It is also where they could look better than they are on S1 alone. T2 is a fixed, deterministic case that every compared configuration must face before the step 5 or step 6 results are judged.

**The rule that still applies (*D-020*).** T2 is additive: it replaces neither S1 nor S2. Every approach being compared must run it through the same evals before any conclusion about the agent team or the knowledge graph.

**Where it runs.** The Tier 2 paths of the shared world (Section 4g). The standalone replay was retired by *D-022*; its design, fixture notes and reference results are in the [history file](docs/build-plan-history.md). Scoring T2 in the harness still has to be built.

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

## 4h. The simulated week (step 3b; scope limit accepted in *D-027*)

**Status.** One week is the **chosen ceiling** on prototype complexity, not a proven minimum horizon. It is the PRD's main test and **gates step 4** (*D-034*); Section 3 has the build parts and the gate. Not built; each part needs Jing's go-ahead. It does not change the S1 recovery, S2, T2, the existing golden examples or the eval pack. A larger horizon, more parts, more tiers or more cells needs a new decision.

**Open: which plant.** The rules below were written on the shared world (Section 4g), whose numbers differ from the PRD's virtual plant. *D-035* (proposed) uses the virtual plant and adds the sister plant, freight services, alternate supplier and Tier 2 lot. Until that is settled, read "same as Section 4g" as describing how the clock and views work, not the quantities.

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

**Status.** No acceptance test is claimed as passed until reviewed against the demo app, which is not built. From the command line only, tests cover the replay-level parts of AT-05 to AT-07 and AT-12 to AT-16 for S1, and of AT-08 for S2.

**Validation status.** No agent has been scored. The no-AI script has been scored on S1 and S2. Both replays use the virtual plant's numbers, which meets *D-023* for S1 and S2.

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

The build order, gates and optional later work are in Section 3. Typed tools are read-only functions with fixed fields and are the only way agents touch plant data. Each step changes one thing and needs its own go-ahead.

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
| 2 | LLMs | A stronger model for planning and orchestration, a small fast one for extraction. Shortlist in PRD Appendix E.3 (*D-025* proposed, *D-031* accepted); the golden set decides |
| 3 | Graph store (step 6) | In-memory (e.g. NetworkX) |
| 4 | Solver | OR-Tools CP-SAT. For S1 and S2, exact schedule arithmetic instead (*D-033*). Reopened in step 3b part 3, because the week is its revisit trigger |
| 5 | UI | One web app with four views (Operations, MAS, Raw trace explorer, Eval Results) as a simple browser client over a small backend; optional SSE for live updates (Section 4d). |
| 6 | Event stream | JSON event replay on a simulated clock; MQTT optional. The shared-world preview streams to the browser over SSE; no MQTT broker is built or claimed (Section 4g) |
| 7 | Traces (step 2) | Versioned local JSONL; OpenTelemetry export optional (Section 4a) |
| 8 | Evals (step 3) | Local Python scorecards plus human-labelled held-out examples; no Microsoft Foundry built-ins (Section 4b) |
| 9 | Tools (step 3a) | Typed, read-only Python functions called directly, with contract tests before any caller is enabled (Section 4c) |
| 10 | Tool transport | Direct Python calls by default; MCP an optional adapter later, once tool semantics stabilize (Sections 3 and 4c) |
| 11 | Hosting | Existing Hostinger VPS, private first, isolated service account, internal-only services; one authenticated HTTPS ingress only if needed. Not deployed or provisioned until authorized (Section 4d). Private VPS release `d877208` serves the shared world at `/` plus the old standalone routes. The *D-022* cleanup requires separate deployment approval |
| 12 | Cross-company scenario | T2 runs in the shared world as a deterministic calculator; it still has to be scored by the harness (Sections 4f, 4g) |
| 13 | The week's plant | The virtual plant plus the shared world's supply network (*D-035*, proposed) |

## 8. Risks

| Risk | Mitigation |
|---|---|
| **The week is too easy or too hard to show a difference** | Headroom check in the week gate; paired variants where one fact changes the right answer; held-back variants fixed in advance; the script is never weakened |
| The week grows into planning software, or takes over the schedule | Hard limits in Section 4h: no MRP, auto-purchasing, production change or new integration; four small parts, each reviewed; a spec on paper before any code |
| The week and the golden set describe different plants | Settle *D-035* in part 1; the week keeps its own case pack and checked numbers |
| AI runs cost more than expected | One run per case first, then report the cost; a spending limit set by Jing; the PRD target is under USD 2 per disruption |
| Agent Zero brings in unsafe behaviour | Optional and outside the sequence; isolated audit first; no demo use without a new decision |
| Traces leak secrets or hidden reasoning | Fixed field list, sanitized errors, no chain-of-thought; trace validation in step 2 |
| Evals reward fluent wording over correct plans | Objective code/solver checks are scored separately from subjective wording and evidence checks; human labels are the reference |
| An automated grader disagrees with people | Any grader (e.g. the optional TypeSafe Jev trial) is compared with human labels and a simpler baseline, offline only; never a gate |
| Replay isn't deterministic, or leaks future records | Fixed event offsets, (time, seq) ordering, and a known-as-of filter tested in step 1 (AT-14, AT-15) |
| Comparisons are confounded | One change per step; same scenarios, initial state, tools and evals |
| Tools drift between the baseline, agent and MAS, or between direct, graph-backed and MCP versions | One step 3a tool set, versioned in the trace; contract tests before any caller is enabled; graph and MCP parity tests on the same fixtures |
| An agent bypasses the tools (free-form queries or writes) | Read-only, bounded tools only; no free-form database or graph query; approvals and writes stay outside the agent catalog |
| Constraint model takes longer than planned | Start with capacity, material and sequence; add changeover and labour later |
| Planner produces unrealistic options | The solver filters them; few-shot examples from the labelled scenarios |
| Scope creep (S3/S4, memory, real integrations) | S3/S4 only after S1 passes; dropped first if the schedule slips |
| Wrong ground-truth labels | Jing reviews the labels; outcomes are derived from events, not hand-set |
| The MAS view shows a staged or invented story instead of what ran | Animate only recorded trace handoffs; label scripted runs; no view before its source step produces real output (Section 4d) |
| Views disagree with the replay or the scorecards | Views read traces and scorecards and never recompute; reconciliation checks on the same run ID and as-of time |
| The demo app exposes traces, services or secrets on the VPS | Private first; one authenticated ingress only if needed; isolated service account; internal-only services; no public trace store or broker; no secrets in the app; deployment only after authorization, with a smoke test |
| UI work pulls effort ahead of the trace and eval steps | Each view is staged behind an existing step and needs its own go-ahead; no gate changes |
| The MAS or graph is judged on single-company cases only, where it may not matter | T2 cross-company comparison gate: no step 5 or step 6 conclusion until T2 has been run through the same evals (Section 4f) |
| The T2 calculator is taken for the solver, or T2 for a replacement of S1/S2 | Section 4f labels it a deterministic calculator whose outputs become solver reference expectations; S1 and S2 stay the MVP |
| A point-in-time view leaks the impact before the Tier 1 confirmation is available | Event- and available-at filtering on every view; minute-by-minute leak tests for every option |
| The *D-022* cleanup is assumed to be deployed because the shared world is (`d877208` still serves the old routes) | The cleanup stays undeployed until Jing's separate go-ahead; status lines name the deployed commit |
| WK results reward ending the week on an empty buffer, or favour one configuration | The next-week commitment's projected exposure counts in the score; setpoint, replenishment rule, inputs and budgets held equal across baseline, agent and MAS; agent repeats with spread; held-out variants (Section 4h) |
| Reconnects double-count, or stale data looks healthy | Run ID + cursor, snapshot-then-resume, idempotent counting; freshness from topic `max_age_s`; explicit stale, uncertain and degraded states; reconnect and stale checks in Section 4e |

# FlowState MVP: Project Plan (Draft)

**Version:** v0.3 draft · **Date:** 2026-12-05 (v0.2: 2026-12-05, v0.1: 2026-11-30) · **Based on:** [PRD.md](PRD.md) v0.3
**Status:** Draft. v0.3 replaces the two-track split with one sequential track (proposed in *D-015*, which would supersede *D-011*). MVP scope, scenarios and contracts are unchanged. **Nothing here approves the simulator:** step 0 is still pending.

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
- The demo passes the PRD acceptance tests (AT-01 to AT-16). S3 and S4 come only after S1 passes; backlog cases aren't built.

## 2. Roles

| Who | Role |
|---|---|
| **Jing** | Reviews and approves: gates, PRs, decisions. Only Jing merges. |
| **Hermes** | Coordinates delivery: branches, task briefs, commits, PRs, status to Jing ([AGENTS.md](AGENTS.md)). |
| **Claude Code** | Edits code and docs and runs tests on Hermes's branches. Codex takes over only on usage limits (*D-012*). |
| **Claude, as development chief of staff** | Helps plan, review and keep the docs consistent. It sits **outside the runtime**: it is never a FlowState agent and never touches an incident. |
| **Runtime orchestrator** (FlowState component) | **Owns the incident** at runtime: incident state, step order, the decision brief. |

## 3. Build sequence

One track, in order. Each step starts only when the previous gate passes and Jing approves it. Each comparison step changes **one thing** and reuses the same scenarios, initial state, tools and evals.

| Step | What | Gate to the next step |
|---|---|---|
| **0** | **Review gate.** Storyboard and virtual plant approved (*D-013*, *D-014*, *D-015*), plus an **explicit go-ahead for the simulator** from Jing. | **Pending.** Nothing below starts until Jing gives the go-ahead. |
| **1** | **Replayable simulation.** Deterministic replay of the 2-cell, 3-SKU plant from the normal 08:00 state (Section 4): mock MES/WMS/QMS/CMMS/TMS/EDI, the approval-gated write path, and the record types in Section 5. Outside-plant ETA records (TMS) and customer order records (EDI 862/866 version, shipment, ASN) use **shared IDs from the simulator's initial feeds onward**. | No-fault, recovery and no-action runs replay identically from the same initial state; S1 and S2 numbers are reproduced by deterministic code; AT-12 to AT-16 pass. |
| **2** | **Eval harness and scripted no-agent baseline.** One command scores every scenario. The baseline is a fixed script that calls the same tools (impact rules, solver, costing) with no LLM, and reuses the shared IDs from step 1. | Baseline scorecard recorded for S1 and S2. |
| **3** | **One agent.** A single LLM agent with the same tools. | Same evals run; results compared with the baseline. |
| **4** | **Minimal multi-agent system (MAS).** Intake → impact → planner → solver → commercial → orchestrator → human approval → execution (*D-008*), with the runtime orchestrator owning the incident. | AT-01 to AT-08 pass; compared with step 3. |
| **5** | **MAS + knowledge graph.** The only change is a graph over the same records and shared IDs. | Incremental comparison with step 4 on the same evals. |
| **6** | **Agent Zero.** First an **isolated audit** (sandbox, synthetic data only, no secrets, no repo write access, no network writes). Then, optionally, the same-eval comparison. | Audit findings reviewed by Jing. It enters the demo path only through a new decision. |

**Fixed in every step:** the solver decides feasibility, not the LLM (*D-004*). A person approves every write. External messages are drafts only. There are no PLC or equipment commands.

**Scenarios and gates (unchanged from *D-014*):** S1 then S2 are the MVP. S3 (delivered lot fails receiving) and S4 (roster double booking) are follow-ons. They're built only after S1 passes AT-01 to AT-07 (step 4 or later), and they're the first thing dropped if time runs short. The backlog cases (supplier cancellation, OEM-confirmed release revision) are written down only. Every case runs alone on 2 cells and 3 SKUs. The earlier, larger plant-data target (about 30 parts, 2 OEMs, 20+ seeded variants, about 40 messages) is kept as a later eval-set extension. It needs its own review and doesn't change the demo plant.

## 4. Demo initial state and replay rules

Details are in [docs/virtual-plant.md](docs/virtual-plant.md) §6a and the PRD acceptance tests.

- **Normal state first.** The demo opens at **08:00, with the clock frozen**, showing the plant running normally. Both cells are running, the confirmed order is shown, and the history panel shows real synthetic evidence (event-derived, not hand-labelled). Nothing is marked at risk.
- **Explicit start.** The presenter clicks **"Start incident"**. That injects the raw Cell A down event (PLC `DOWN`, nutrunner fault) at 08:00 and releases the clock. No fault exists before the click.
- **Impact is derived, not labelled.** The 12 premium slots on `SHP-0920` are found by deterministic rules over the authoritative records (MES slots, the confirmed EDI order, WMS racks), not by AI and not from a risk flag already in the data.
- **No-fault eval run.** The eval harness starts the no-fault run's clock programmatically (or through a separate eval control). It does not depend on leaving the demo on its frozen 08:00 screen.
- **Determinism.** Event times are fixed offsets in the scenario script. Events are ordered by simulated time, then a stable, script-assigned sequence number as tie-breaker. A view or agent deciding as of time *t* sees only records whose event time is ≤ *t* and that were available (ingested) by *t* (no future leakage).
- **Targets, not results.** The run outcomes in virtual-plant §6a are acceptance targets until step 1 is built and passes; none is validated yet.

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
| 3 | Graph store (step 5) | In-memory (e.g. NetworkX) |
| 4 | Solver | OR-Tools CP-SAT |
| 5 | UI | Simple Python web UI (e.g. Streamlit) |
| 6 | Event stream | JSON event replay on a simulated clock; MQTT optional |

## 8. Risks

| Risk | Mitigation |
|---|---|
| Simulator go-ahead slips | Steps 1–6 wait; review artifacts stay static. No workaround builds |
| Replay isn't deterministic, or leaks future records | Fixed event offsets, (time, seq) ordering, and a known-as-of filter tested in step 1 (AT-14, AT-15) |
| Comparisons are confounded | One change per step; same scenarios, initial state, tools and evals |
| Constraint model takes longer than planned | Start with capacity, material and sequence; add changeover and labour later |
| Planner produces unrealistic options | The solver filters them; few-shot examples from the labelled scenarios |
| Agent Zero brings in unsafe behaviour | Isolated audit first; no demo use without a new decision |
| Scope creep (S3/S4, memory, real integrations) | S3/S4 only after S1 passes; dropped first if the schedule slips |
| Wrong ground-truth labels | Jing reviews the labels; outcomes are derived from events, not hand-set |

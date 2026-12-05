# FlowState MVP: Project Plan (Draft)

**Version:** v0.2 draft · **Date:** 2026-12-05 (v0.1: 2026-11-30) · **Based on:** [PRD.md](PRD.md) v0.2 · v0.2 adds the demo gate and acceptance tests in Section 3a (*D-014*); the MVP scope and the split are unchanged · **Team:** 2 people (Partner A, Partner B; names to be filled in)
**Status:** Draft for discussion with the build partner. Ownership and stack choices are proposals until agreed (see *D-011* in the [decision log](docs/decision-log.md)).

---

## 1. Goal

In 6 weeks, build a demo of the MVP loop from the PRD, running on synthetic data:

> **Disruption detected → blast radius traced → recovery options generated → feasibility checked by a solver → options costed with citations → ranked decision brief → human approves → plan executed into mock systems → outcome logged.**

This covers user stories **US-001 to US-007 (all P0)**. US-008 (memory) and US-009 (policy weights) are stretch goals.

**Demo success criteria** (from the PRD's metrics and guardrails):
- The two scripted scenarios (inbound delay, machine outage) each run end to end, from disruption to approved plan, in **under 20 minutes** including human review.
- Blast-radius recall is **≥ 98%** and extraction field F1 is **≥ 95%** on the labeled scenario set.
- Every displayed option has a solver verdict, and every cost or fact carries a citation or the label "unknown."
- There are zero writes to mock systems without an approval.
- The demo opens with the "Meet the plant" overview and passes the acceptance tests in Section 3a. Follow-on cases S3 and S4 come only after S1 passes; backlog cases are not built.

---

## 2. How the build is split

The build is split into **two tracks with a clear seam**. The deterministic plant core (data, graph, solver, mock systems) is on one side; the AI agents and the user experience are on the other. Each partner can work independently against agreed **interface contracts** (Section 4) and stub the other side until integration.

| | **Track A: Plant Core & Data** | **Track B: Agents & Experience** |
|---|---|---|
| **In one line** | The "digital plant" the agents reason over, and the tools that must be exactly right | The reasoning, orchestration and decision UI that turns data into an approved plan |
| **Best fit for** | Someone comfortable with data modeling, Python, optimization/OR or supply-chain domain logic | Someone comfortable with LLM prompting and agent frameworks, RAG and front-end/UX |
| **Components owned** | A1 Synthetic plant & scenario generator · A2 Plant ontology (knowledge graph) · A3 Impact agent (graph traversal) · A4 Feasibility verifier (constraint solver) · A5 Mock systems & execution tools | B1 Intake agent (extraction) · B2 Recovery planner agent · B3 Commercial agent (contract RAG + costing) · B4 Orchestrator & decision brief · B5 Approval UI · B6 Eval harness |
| **PRD sections owned** (course weeks) | W2 component risk table (A-components), W4 data requirements | W3 model requirements & evals, W4 prompt strategy |
| **Shared** | Interface contracts, end-to-end integration, demo script, Responsible AI section, W5 pricing | |

**Why this seam:** it follows PRD decision *D-004*. The LLM generates and explains (Track B); deterministic tools decide feasibility, impact and execution (Track A). Each side can be tested on its own, and the riskiest AI component (the planner) and the riskiest trust component (execution) belong to different people, so neither person is overloaded.

### Component map (who owns what)

```mermaid
flowchart LR
    subgraph A["Track A: Plant Core & Data"]
        A1["A1 Synthetic plant<br/>& scenario generator"]
        A2[("A2 Plant ontology<br/>knowledge graph")]
        A3["A3 Impact agent<br/>graph traversal"]
        A4["A4 Feasibility verifier<br/>constraint solver"]
        A5["A5 Mock MES / ERP / freight<br/>+ execution tools"]
    end

    subgraph B["Track B: Agents & Experience"]
        B1["B1 Intake agent<br/>extraction"]
        B2["B2 Recovery planner agent"]
        B3["B3 Commercial agent<br/>contract RAG + costing"]
        B4["B4 Orchestrator<br/>+ decision brief"]
        B5["B5 Approval UI"]
        B6["B6 Eval harness"]
    end

    A1 -->|"events, messages"| B1
    A1 --> A2
    B1 -->|"DisruptionEvent"| B4
    B4 <-->|"ImpactResult"| A3
    A3 <--> A2
    B4 <-->|"RecoveryOption[]"| B2
    B4 <-->|"VerificationResult"| A4
    B4 <-->|"CostedOption[]"| B3
    B4 -->|"DecisionBrief"| B5
    B5 -->|"approved plan"| A5
    A5 -->|"ExecutionRecord"| B4
    A1 -.->|"labeled ground truth"| B6
```

---

## 3. Component breakdown

### Track A: Plant Core & Data

| ID | Component | Scope for the MVP | Done when | PRD link |
|---|---|---|---|---|
| A1 | **Synthetic plant & scenario generator** | One seating plant: about 30 part numbers, 2 lines, a BOM, inventory, a 2-day production sequence (mock EDI 862/866), 2 OEM customers, carrier shipments with ETAs. A scenario script that emits UNS-style events (MQTT topics or a JSON stream) plus about 40 free-text carrier/supplier messages. **Ground-truth labels** for every scenario: affected orders, feasible options, best option. | Both demo scenarios plus 20 or more variant scenarios generate reproducibly from a seed; labels are reviewed by both partners. | US-001, US-002; W4 data |
| A2 | **Plant ontology** | Graph of Part → BOM → WorkOrder → SequenceSlot → Shipment → Customer → ContractTerm, and Carrier → Shipment. Loaded from A1. | Queries return correct relationships for all scenario parts. | Moat layer 2 |
| A3 | **Impact agent** | Given a `DisruptionEvent`, it traverses the graph and returns affected orders, slots and shipments plus time-to-runout. Deterministic; no LLM needed in the MVP. | ≥ 98% recall on the labeled set; < 5 s per query. | US-002 |
| A4 | **Feasibility verifier** | Constraint model (e.g. OR-Tools CP-SAT) for line capacity, changeover times, labor per shift, material on hand and sequence rules. Takes `RecoveryOption[]` and returns a verdict plus the binding constraint for each. | 100% agreement with hand-labeled feasibility on the scenario set; < 10 s per batch. | US-004, *D-004* |
| A5 | **Mock systems & execution tools** | Mock MES schedule, ERP stock transfer and freight booking, each with a read/write API. Tool functions the execution step calls. Writes are **rejected unless an approval token is present**. Each write produces an audit-log entry. | An approved plan updates the mock schedule; an unapproved call is rejected and logged; actions can be undone (reset) for demo reruns. | US-007, zero-unapproved-writes guardrail |

### Track B: Agents & Experience

| ID | Component | Scope for the MVP | Done when | PRD link |
|---|---|---|---|---|
| B1 | **Intake agent** | Small/fast LLM extracts part, quantity, cause and new ETA from messages, with a confidence score and source link; UNS events are normalized. Low confidence goes to the human-review path. | ≥ 95% field F1 on the labeled message set (B6). | US-001 |
| B2 | **Recovery planner agent** | LLM generates 3–6 options (resequence, alternate line, stock transfer, expedite, partial ship + notify) from the impact result and plant playbooks; structured JSON output. | Option types cover the labeled best option in ≥ 90% of scenarios. | US-003 |
| B3 | **Commercial agent** | RAG over 3–5 synthetic contract/supplier-agreement documents plus a rate card. Each cost line cites its clause and page, or says "unknown." | 100% of cost lines carry a citation or "unknown"; zero fabricated clauses in the eval set. | US-005 |
| B4 | **Orchestrator & decision brief** | Coordinates B1 → A3 → B2 → A4 → B3, holds incident state, ranks options by policy weights, and builds the brief (evidence, trade-offs, binding constraints). Re-verifies when the user edits a plan. | End-to-end run of both demo scenarios with no manual steps other than the approval. | US-006, *D-008* |
| B5 | **Approval UI** | One screen: disruption summary, blast radius, ranked options with "why," source links, approve/edit/reject with reason code, and an execution status view. | A first-time viewer can approve a plan in under 2 minutes in a hallway test, and AT-01 to AT-03 pass ("Meet the plant" first, a Start control, the same map and countdown in the live view; Section 3a). | US-006, US-007 |
| B6 | **Eval harness** | Runs every scenario and scores extraction F1, blast-radius recall, option coverage, citation rate and time-to-plan; produces an HHH summary for the course eval sheet. | One command produces the scorecard; it runs before each weekly demo. | W3 evals |

### 3a. Demo gate and acceptance (*D-014*)

The full acceptance tests (AT-01 to AT-11) are in the PRD under "Demo scope gate and acceptance tests". The static review cases are in [docs/virtual-plant.md](docs/virtual-plant.md) §7a–7c, and an offline UX storyboard is in [docs/review-storyboard.html](docs/review-storyboard.html).

| Step | What | Owner | Gate to the next step |
|---|---|---|---|
| 1 | **S1 machine outage** end to end, opening with "Meet the plant" (flow supplier → receiving → cells → racks/OEM, 36 seats by 09:20 incl. 12 premium, the materials manager role, plain-label stack collapsed, one "Start demo" button). Then the same map and countdown in the live view, and the agent swimlane intake → impact → planner → solver (reject/replan) → commercial → orchestrator → human approval → execution, with external messages as drafts only | A (data, solver, mocks), B (agents, UI) | AT-01 to AT-07 pass |
| 2 | Inbound delay (S2), still MVP scope | A + B | AT-08 passes |
| 3 | *Demo follow-on* S3: delivered lot fails receiving (revision, open vs closed holds, released transfer checks) | A (fixture already reviewed), B | Only after step 1 passes; AT-09 |
| 4 | *Demo follow-on* S4: roster double booking (qualified operator loan, minimum crew, safe pause, two approvals) | A, B | Only after step 1 passes; AT-10 |
| — | *Backlog*: supplier cancellation; OEM-confirmed release revision | — | Not built, not tested (AT-11) |

Steps 3 and 4 don't add cells, SKUs or simultaneous incidents. If the schedule slips, they are dropped before anything in steps 1–2. B5's "done when" now includes AT-01 to AT-03.

---

## 4. Interface contracts (agree in week 1, then change only by mutual review)

These JSON schemas are the seam between the tracks. Each partner builds against them and uses **stubs** (hard-coded example payloads) for the other side until the real component lands.

| Contract | Producer → Consumer | Key fields |
|---|---|---|
| `DisruptionEvent` | B1 → B4, A3 | id, type (inbound_delay / machine_outage), part_id, qty, cause, new_eta, confidence, source_refs[] |
| `ImpactResult` | A3 → B4, B2 | event_id, affected_orders[], affected_slots[], affected_shipments[], time_to_runout_min, severity, record_refs[] |
| `RecoveryOption` | B2 → A4, B3 | option_id, type, actions[] (e.g. resequence, transfer, expedite), assumptions[], rationale |
| `VerificationResult` | A4 → B4 | option_id, feasible (bool), binding_constraints[], solver_version |
| `CostedOption` | B3 → B4 | option_id, cost_lines[] {category, amount or "unknown", citation} |
| `DecisionBrief` | B4 → B5 | incident_id, ranked_options[], policy_version, evidence[], data_freshness |
| `ApprovedPlan` / `ExecutionRecord` | B5 → A5 → B4 | plan_id, approver, approval_token, actions[], results[], audit_ids[] |

The contracts live in `/contracts` as JSON Schema files, with one sample payload per contract. Those samples are also the stubs.

---

## 5. Timeline (6 weeks, aligned with course weeks)

Tentative dates assume a start on 2026-11-30. The year-end holidays fall in weeks 4–5, so check both partners' availability early.

```mermaid
gantt
    title FlowState MVP build (two tracks)
    dateFormat YYYY-MM-DD
    axisFormat %b %d
    section Shared
    Kickoff, contracts, repo setup        :s1, 2026-11-30, 5d
    Integration (end-to-end)              :s2, 2026-12-21, 10d
    Demo hardening + final PRD             :s3, 2027-01-04, 5d
    section Track A
    A1 synthetic plant + scenarios         :a1, 2026-12-01, 9d
    A2 ontology + A3 impact                :a2, 2026-12-07, 7d
    A4 feasibility verifier                :a4, 2026-12-10, 9d
    A5 mock systems + execution tools      :a5, 2026-12-17, 7d
    section Track B
    B6 eval harness skeleton               :b6, 2026-12-01, 4d
    B1 intake agent                        :b1, 2026-12-03, 7d
    B2 planner + B3 commercial             :b2, 2026-12-09, 10d
    B4 orchestrator + B5 approval UI       :b4, 2026-12-16, 10d
```

| Week | Milestone (checkpoint demo at end of week) | Track A | Track B | Course PRD section due |
|---|---|---|---|---|
| 1 | **M0: Contracts frozen.** Repo, schemas, stubs, one hand-written scenario | Plant spec, start A1 | Eval harness skeleton, start B1 | W2: prioritization + roadmap |
| 2 | **M1: Data in, disruption out.** Scenario stream → B1 extracts a `DisruptionEvent` | A1 done, A2 + A3 started | B1 meets its F1 target on 40 messages | W2 risk table finalized |
| 3 | **M2: Options exist.** Impact + raw options for both scenarios (stubbed verifier) | A3 done, A4 in progress | B2 + B3 working against stubs | W3: model requirements + evals |
| 4 | **M3: Verified and costed.** Solver verdicts and cited costs in a draft brief | A4 done, A5 in progress | B4 orchestration, B5 UI first version | W3 launch criteria |
| 5 | **M4: End-to-end loop.** Approve in the UI → mock systems update → outcome logged | A5 done, integration fixes | Integration, B6 full scorecard | W4: data, prompts, Responsible AI |
| 6 | **M5: Demo-ready.** Both scenarios rehearsed; scorecard meets targets; stretch US-008/009 if time allows | Demo scenario polish | Demo UX polish | W5: pricing; PRD v1.0 |

---

## 6. Working agreements

- **Repo layout** (proposal): `/contracts` (schemas and stubs) · `/plant` (A1, A2, A5) · `/core` (A3, A4) · `/agents` (B1–B4) · `/ui` (B5) · `/evals` (B6) · `/docs`.
- **Branches and reviews:** one branch per component (`a4-verifier`, `b2-planner`). Each pull request gets one review from the other partner. Contract changes always need both partners' review.
- **Cadence:** 30-minute sync twice a week. At the end of each week, record a demo of that week's milestone; it doubles as course progress.
- **Definition of done for a component:** it meets its contract, has its "done when" metric reported in B6, has a short README with how to run it, and has its risks noted in the PRD's W2 table.
- **Decisions:** any choice that changes the PRD or the split gets a decision-log entry (*D-0xx*).
- **Keys and data:** API keys live in `.env` (never committed). Synthetic data only; no real company data.

---

## 7. Open decisions to make together (week 1)

| # | Decision | Proposed default | Why |
|---|---|---|---|
| 1 | Who takes which track | Decide by skills fit (Section 2) | Ownership should match strengths; the seam keeps either assignment workable |
| 2 | Agent framework | A lightweight orchestration library or plain Python with typed tool calls | Keeps agent logic easy to evaluate and explain; avoids framework lock-in |
| 3 | LLMs | One stronger model for planning/orchestration, one small fast model for extraction | Matches the PRD's W3 draft requirements |
| 4 | Graph store | In-memory graph (e.g. NetworkX) for the MVP | No infrastructure needed; swap to a graph DB after the MVP |
| 5 | Solver | OR-Tools CP-SAT | Free, well documented, good fit for scheduling constraints |
| 6 | UI | Simple Python web UI (e.g. Streamlit) | Fastest path to an approval screen; good enough for the demo |
| 7 | Event stream | JSON event replay (MQTT optional) | MQTT adds realism but is not needed to prove the loop |

---

## 8. Risks to the plan

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| Constraint model takes longer than planned (A4) | Blocks M3 | Start with 3 constraints (capacity, material, sequence) and add changeover and labor later; Track B uses stub verdicts until then | A |
| Planner produces unrealistic options (B2) | Weak demo | Few-shot examples from the labeled scenarios; the solver filters infeasible ones anyway | B |
| Contract drift between tracks | Integration breaks in week 5 | Contracts frozen at M0; changes need both reviews; integration smoke test runs from week 3 | Both |
| Holiday availability (weeks 4–5) | Lost days | Agree on availability in week 1; front-load each track's riskiest component | Both |
| Scope creep (memory, multi-plant, real integrations) | Misses MVP | Hold P0 only until M4 is passed; stretch items only in week 6 | Both |
| Ground-truth labels wrong or biased toward one person's view | Evals look good but mislead | Both partners review every label; disagreements are logged and resolved before M2 | Both |

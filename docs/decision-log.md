# FlowState: Product Decision Log

This log records how FlowState's product decisions were made: the options considered, the evidence, what was traded away, and what would make us change course. It goes alongside [PRD.md](../PRD.md) and the checklist results in [self-evaluation.md](self-evaluation.md).

**Conventions**
- **Append-only.** Entries are never deleted or rewritten. When a decision changes, a new entry is added (`Supersedes D-00X`) and the old one is marked `Superseded by D-00Y`.
- **Status values:** Proposed · Accepted · Superseded.
- **Every PRD revision** bumps the PRD version, adds a row to the revision history, and adds an entry for each material change. The PRD references entries inline (e.g. *D-001*).
- **Revisit trigger:** each entry names the evidence that would reopen it, so decisions are tested rather than defended.

---

## Decision index

| ID | Date | Decision | Status | PRD sections affected |
|---|---|---|---|---|
| D-001 | 2026-11-27 | Target industry: automotive Tier-1 suppliers (JIT/JIS) | Accepted | 1 (problem, persona, worth solving) |
| D-002 | 2026-11-27 | Position as plant-level recovery decision that complements visibility and planning platforms | Accepted | 1 (competition, moat), W5 (GTM) |
| D-003 | 2026-11-27 | MVP narrowed to one persona, one job, one loop | Accepted | 1 (persona), 2 (stories), W2 (roadmap) |
| D-004 | 2026-11-27 | Solver decides feasibility, not the LLM; every write needs human approval in the MVP | Accepted | 2 (flow, agents), W3, W4 (RAI) |
| D-005 | 2026-11-27 | North Star = time-to-approved-recovery-plan | Accepted | 1 (metrics) |
| D-006 | 2026-11-27 | Repo Markdown is the PRD's source of truth | Accepted | All (format) |
| D-007 | 2026-11-27 | First draft scope: Week 1 written in full, Weeks 2–5 preliminary | Accepted | W2–W5 |
| D-008 | 2026-11-27 | Agent decomposition: 6 agents + deterministic verifier + learning loop | Accepted | 2 (architecture) |
| D-009 | 2026-11-27 | Explicit kill / pivot criteria tied to discovery interviews | Accepted | Assumptions |
| D-010 | 2026-11-27 | GTM wedge: free shadow-mode design-partner pilots | Accepted | W5 |
| D-011 | 2026-11-30 | Build split into two tracks: Plant Core & Data vs Agents & Experience | Superseded by D-015 | PROJECT-PLAN.md; W2 |
| D-012 | 2026-12-04 | AI agent workflow: Hermes works through branches + PRs; Claude Code first, Codex when Claude hits its limit | Accepted | None (process); AGENTS.md |
| D-013 | 2026-12-04 | Virtual plant v0.1: static two-cell, three-SKU seat-module review slice; phase 2 blocked pending review | Accepted | None (no PRD change); docs/virtual-plant.md, plant/ |
| D-014 | 2026-12-05 | Review artifacts only: gated follow-on cases S3/S4, demo acceptance tests and a static storyboard; no simulator | Accepted | 2 (demo scope gate, acceptance tests), W2 roadmap note; PROJECT-PLAN.md §1, §3, §3a; docs/virtual-plant.md, plant/, docs/review-storyboard.html |
| D-015 | 2026-12-05 | One sequential build track (baseline → one agent → MAS → MAS+graph → Agent Zero audit); normal 08:00 initial state with explicit "Start incident"; replay rules. Supersedes D-011 | Accepted | 2 (Meet the plant, AT-01, AT-02, AT-12 to AT-16); PROJECT-PLAN.md (rewritten); docs/virtual-plant.md §6a, §11; docs/review-storyboard.html |
| D-016 | 2026-12-12 | Review outcome: storyboard and plant approved, Line A simulation only authorized; mandatory trace-system step after replay; locally built evals, objective checks separate from subjective; optional offline TypeSafe Jev comparison | Accepted | None (no PRD change); PROJECT-PLAN.md v0.4 §3, §4a, §4b, §7, §8 |
| D-017 | 2026-12-12 | Typed read-only tool layer (step 3a) before the first LLM agent; knowledge graph only as a backend behind bounded tools in step 6; MCP an optional later transport adapter | Proposed | None (no PRD change); PROJECT-PLAN.md v0.5 §3, §4c, §7, §8 |
| D-018 | 2026-12-12 | One demo web app with four views (Operations, MAS, Raw trace explorer, Eval Results) on a shared run ID and timeline; views staged behind existing steps; private hosting planned on the existing Hostinger VPS, no deployment now | Proposed | None (no PRD change); PROJECT-PLAN.md v0.6 §3, §4d, §7, §8 |
| D-019 | 2026-12-12 | First private browser review (step 2a): replay-driven simulated UNS streamed over SSE with run ID and cursor, default operations dashboard; after a minimal event/trace contract, before the full trace system, evals and MAS; separate build and VPS deployment approvals, no deployment now | Proposed | None (no PRD change); PROJECT-PLAN.md v0.7 §3, §4d, §4e, §7, §8 |
| D-020 | 2026-12-13 | Independent synthetic Tier 2 supplier-lot hold scenario (T2) as a cross-company comparison gate before the MAS or graph is judged; additive to S1/S2; deterministic calculator now, solver later; interactive point-in-time `/tier2` review, not live UNS; changed version not approved for deployment | Accepted | None (no PRD change); PROJECT-PLAN.md v0.8 §3, §4f, §7, §8; README.md |
| D-021 | 2026-12-13 | One shared-world operations replay for both lines and the Tier 2 supply story. Standalone previews serve regression checks | Accepted | None (no PRD change); PROJECT-PLAN.md v0.9 §3, §4g; README.md |
| D-022 | 2026-12-13 | Keep only the shared-world simulation runnable; remove the standalone Line A and Tier 2 previews, routes, CLIs and runtime tests from the current tree (git history keeps them). Supersedes only D-021's retention of the standalone previews for regression checks; S1 and T2 replay gates checked against shared-world outcomes. Not deployed (VPS runs `d877208`) | Accepted | None (no PRD change); PROJECT-PLAN.md v0.10 §3, §4e, §4f, §4g, §7, §8; README.md |
| D-023 | 2026-12-30 | Virtual-plant v0.1 numbers (fixture + tests) are the demo and eval ground truth for S1 and S2; the shared world must be reconciled before the step 3 harness scores real runs | Accepted | 2 (ground-truth note), W3 §5.4; docs/evals/ |
| D-024 | 2026-12-30 | First eval pack: HHH-builder structure, three layers for the MAS (end-to-end, per agent, handoff), local evaluators, expert refinement before thresholds freeze; Foundry mapping kept for a later portfolio port | Accepted | W3 §5.4, §6; docs/evals/ |
| D-025 | 2026-12-30 | Model shortlist: Opus 5.6 orchestrator/planner, Sonnet 5.6 commercial and judge, Haiku 5.5 intake; Gemini 4 Neon in the bake-off; golden set decides | Proposed | W3 §5.1–5.3, W5 §9.1 |
| D-026 | 2026-12-30 | Pricing direction: per-plant annual subscription after a free shadow pilot, directional USD 8–12K per plant per month; value-based tier later | Proposed | W5 §9 |
| D-027 | 2026-12-31 | Capstone ceiling: one bounded one-week follow-on (WK) on the same shared world and clock (7 calendar days, 2 cells, 3 SKUs, Tier 2 cap, one policy-controlled premium blower part); baseline vs one agent vs MAS on equal budgets; design only, not a build go-ahead; S1, D-023, S2 and the golden set unchanged | Accepted | 2 (scope gate note), W2 §4 (roadmap); PROJECT-PLAN.md v0.12 §3, §4h, §8 |
| D-028 | 2027-01-01 | PRD scoped to the learning prototype: course sections beyond it (roadmap, launch, monitoring, market size, pricing, costs) are summarized in one appendix with the reason; acceptance tests AT-01 to AT-16 live in PROJECT-PLAN.md §4i | Accepted | All (structure); PROJECT-PLAN.md v0.13 §4i |
| D-029 | 2027-01-01 | Prototype North Star = successful recovery rate, with primary, secondary and guardrail metrics beneath it; *D-005* (time to approved plan) stays the North Star for a real-plant pilot | Accepted | 6, Appendix B.1 |
| D-030 | 2027-01-01 | Evals start with 15 core questions, five per category; the other 15 are kept for later; expert sessions add what is missing instead of reviewing the list | Accepted | 6, Appendix B.2–B.3; docs/evals/ |
| D-031 | 2027-01-01 | Self-hosting shortlist: Ling 3.3 Flash and DeepSeek V4.1 Flash 1214, both MIT-licensed, join the golden-set bake-off; adds to *D-025* | Accepted | Appendix E.3 |
| D-032 | 2027-01-01 | Step 2 sign-off uses the PRD's four S1 paths; Claude Code extends the trace tool on `claude/s1-canonical-traces`, and Hermes stops `hermes/reconciled-s1-traces` | Accepted | None (no PRD change); PROJECT-PLAN.md §3, §4a |
| D-033 | 2027-01-01 | The S1 checker uses exact arithmetic on the simulator's schedule; OR-Tools is not added until a plan must be searched for | Accepted | None (no PRD change); PROJECT-PLAN.md §4c, §7 |
| D-034 | 2027-01-01 | Build the simulated week before any agent (step 3b, gates step 4), with a headroom check; Agent Zero becomes optional. Amends the order in D-015 and the "blocks no gate" rule in D-027 | Accepted | None (no PRD change); PROJECT-PLAN.md v1.0 §3, §4h |
| D-035 | 2027-01-01 | The week uses the virtual plant, with the shared world's supply network added | Proposed | None (no PRD change); PROJECT-PLAN.md v1.0 §4h, §7 |

## Revision history (how the design changed per iteration)

| PRD version | Date | Decisions introduced | What changed in the PRD | Commit |
|---|---|---|---|---|
| v0.1 | 2026-11-27 | D-001 to D-010 | First draft from the course spreadsheet idea. Industry chosen; scope narrowed from "plant-to-logistics flow optimization" to "line-down recovery decision"; Week 1 written in full; Weeks 2–5 outlined. After the PRD self-eval: primary metrics cut from 5 to 2 (quality metrics split out); validation plan, kill criteria and GTM wedge added. | [2c85e8d](https://github.com/jingli-528/flowstate-mas/commit/2c85e8d) |
| v0.2 | 2026-12-05 | D-014 | Section 2 gains "Demo scope gate and acceptance tests": MVP unchanged (S1 + inbound delay); S3/S4 gated behind S1; two backlog cases documented only; required "Meet the plant" overview, start control, map/countdown continuity, agent swimlane order; AT-01 to AT-11. Roadmap note added. | [cd2381a](https://github.com/jingli-528/flowstate-mas/commit/cd2381a) |
| v0.3 | 2026-12-05 | D-015 | "Meet the plant" opens on the normal 08:00 state with the clock frozen and synthetic baseline evidence; "Start demo" becomes "Start incident", which injects the raw Cell A down event and releases the clock; AT-01/AT-02 reworded; AT-12 to AT-16 added (derived impact, three runs from one initial state, deterministic timing, no future leakage, separate records). MVP scope and S1 numbers unchanged. | [3ab575d](https://github.com/jingli-528/flowstate-mas/commit/3ab575d) |
| v1.0 | 2026-12-30 | D-023 to D-026 | Weeks 2–5 written in full: workflow and component breakdown with validation loops, risk table for all components and an eight-check deep dive on the three high-risk ones, prioritized stories, roadmap tied to PROJECT-PLAN steps; model requirements, benchmark mapping and model comparison; eval strategy, HHH summary, shadow-mode experiment, launch criteria and monitoring; data requirements and per-agent prompt strategy; Responsible AI template answers and RAFT-S; cost/accuracy trade-off, costs, TAM/SAM/SOM, pricing and revenue scenarios. TL;DR gains Evals and Business model rows; Week 1 gains the ground-truth note. First eval pack in docs/evals/. MVP scope unchanged. | [4fcf071](https://github.com/jingli-528/flowstate-mas/commit/4fcf071) |
| v1.1 | 2026-12-31 | D-027 (proposed) | Scope gate gains a note and the roadmap gains §4.1: a bounded one-week capstone follow-on (WK) on the shared world, as the chosen ceiling on prototype complexity, design only. MVP scope, S1, S2, acceptance tests and golden set unchanged. | Pending review |
| v1.2 | 2026-12-31 | None | Editorial revision for professional review. No change to scope or requirements. | [385badd](https://github.com/jingli-528/flowstate-mas/commit/385badd) |
| v1.3 to v1.8 | 2027-01-01 | None logged | Word-only drafts, never committed. The one-week design became the starting scope (v1.3); pilot, rollout and commercialization plans were removed (v1.6); the body was shortened and the workflow, scenario codes and agent roles added (v1.8). | Not in the repo |
| v1.9 | 2027-01-01 | D-028 | Sharper case for agents over rules (§1.1); workflow and agent team shown as diagrams; "shared world" defined, with the planned knowledge graph (build order unchanged, *D-015*, *D-017*); appendices trimmed, with Appendix G summarizing the abstracted course sections; AT-01 to AT-16 moved to PROJECT-PLAN.md §4i (in the v1.8 wording, which covers four S1 paths in AT-13 and adds detail to AT-05; no test or threshold is loosened). No number, threshold or build change. | Pending review |
| v1.10 | 2027-01-01 | D-029 (proposed) | Metrics arranged as a North Star with primary, secondary and guardrail levels; all 30 HHH questions listed; observability added to §6; Appendix C cut to the rules a reader needs; separate Responsible AI and regulatory appendices removed (§7 states the boundaries); assumptions folded into §7; prompt strategy moved to PROJECT-PLAN.md §4j. Amends *D-028*: Appendix G now only names what is left out, without summaries; the full text stays in `PRD.md` v1.2 in git history. No agent, threshold or build change. | Pending review |
| v1.11 | 2027-01-01 | D-030, D-031 (proposed) | Helpful, Honest and Harmless questions cut from 30 to 15 in the PRD and the gate; expert sessions made additive; two open-weight models added with independent benchmarks; revision history removed from the PRD (this table keeps it). No scenario or threshold value changes. | Pending review |
| v1.12 | 2027-01-01 | None new; D-029 and D-031 accepted | Appendices shortened: component table condensed (A.1), scope gate and build sequence (A.3), the S1 explanation (C.1), and data, customer and competition detail (E.1, F.1, F.3) moved unchanged to PROJECT-PLAN.md §4k. No requirement, threshold or build change. | Pending review |
| v1.13 | 2027-01-01 | None | Final version. The sister plant's spare stock is now named in the scope (§2), the shared world (§4) and the week's dilemma (Appendix C.2), matching PROJECT-PLAN.md §4g–4h. One build-status note removed. No scope, requirement or threshold change. | Pending merge |

---

## Entries

### D-001: Target industry: automotive Tier-1 suppliers
**Status:** Accepted · **Date:** 2026-11-27 · **PRD version:** v0.1

**Context.** The original idea covered "manufacturing" generally. Course feedback (Mahesh Yadav) was to pick one specific industry. The goal is a problem painful enough to be commercially viable, ideally mission-critical, where minutes matter.

**Options considered**

| Option | For | Against |
|---|---|---|
| **Automotive Tier-1 (JIT/JIS)** | Highest measured downtime cost ($2.3M/hr, Siemens 2024); suppliers pay expedited freight; daily disruptions; one clear operator persona; synthetic data is easy to build | Crowded with planning and visibility vendors |
| Automotive Tier-2 / mid-market | Less competition; priced out of enterprise suites | Smaller budgets, lower digital maturity, weaker data access |
| Medical devices / pharma | Patient-safety stakes; strong audit-trail need | FDA/GxP validation slows autonomous AI; long buying cycles; hard 6-week MVP |
| Electronics (EMS) | Chronic component shortages; very messy multi-customer data | Pain is less "stop-the-line" urgent |
| Aerospace & defense | Very high cost per hour (AOG, final assembly) | Few, slow buyers; ITAR/export-control data limits |

**Decision.** Automotive Tier-1 suppliers shipping just-in-time / just-in-sequence to OEM assembly plants.

**Rationale and evidence.** Automotive has the highest cost per hour of unplanned downtime in Siemens' 2024 study, 2× its 2019 level, with explicit knock-on effects "down the supply chain" ([Siemens TCOD 2024](https://assets.new.siemens.com/siemens/assets/api/uuid:1b43afb5-2d07-47f7-9eb7-893fe7d0bc59/TCOD-2024_original.pdf)). Buyers generally expect suppliers to pay expedited freight, which can cost tens of thousands of dollars a day by air ([Michigan Bar Journal, 2019](https://www.michbar.org/file/barjournal/article/documents/pdf4article3774.pdf)). The pain lands on a specific budget owner.

**Trade-offs.** We take on a crowded neighborhood in exchange for the sharpest, best-documented pain. Tier-2 mid-market stays a later expansion.

**Consequences.** Persona, scenarios, data model (EDI 830/862/866, sequence slots) and competitive analysis are all automotive-specific.

**Revisit trigger.** Fewer than 3 of 10 discovery interviewees can name a recent disruption that cost premium freight or a chargeback (*D-009*).

---

### D-002: Positioning: plant-level recovery decision, complementary to incumbents
**Status:** Accepted · **Date:** 2026-11-27 · **PRD version:** v0.1

**Context.** A sanity check asked whether project44 and others already offer autonomous multi-agent systems for this problem.

**Findings.**
- project44 launched six logistics-side agents on April 8, 2026: freight procurement, disruption management, network ops, exceptions, slot booking and carrier onboarding. It orchestrates "across our own agents and the broader ecosystem" ([project44](https://www.project44.com/press-releases/project44-launches-ai-agent-portfolio-at-decision44-built-on-a-decade-of-context-skills-and-orchestration/)). None are production-scheduling agents.
- Blue Yonder launched production planning and scheduling at ICON (May 2026) that produces "feasible plans that account for real material and capacity availability" ([diginomica](https://diginomica.com/icon-2026-blue-yonders-cognitive-platform-keeps-taking-shape-and-customers-are-starting-see-results)). This is the closest threat.
- Kinaxis Maestro Agents work "with human-in-the-loop guardrails," and production-scheduling agents are "real today" in recommend-and-approve mode ([Tellius](https://www.tellius.com/resources/blog/agentic-ai-in-supply-chain-use-cases-platforms-and-whats-shipping-2026)).

**Options considered.** (a) Compete head-on as an agentic planning suite. (b) Build another logistics-visibility layer. (c) **Own the seam**: the minutes-scale plant recovery decision that joins shop-floor state, in-transit freight and contract exposure, integrating with incumbents.

**Decision.** (c). Position as "line-down recovery decision engine, not a planning suite."

**Rationale.** Each incumbent covers one side of the seam. A plant-level, minutes-scale decision with solver verification and contract-cited costing is not what any of them publicly offers today. project44's open orchestration turns a competitor into a possible channel.

**Trade-offs.** We depend on incumbents' data and APIs, and a partner could later build the same capability.

**Revisit trigger.** Blue Yonder, Kinaxis or project44 ships a plant-execution recovery agent that combines live shop-floor state with freight and contract context. Reviewed quarterly.

---

### D-003: MVP scope: one persona, one job, one loop
**Status:** Accepted · **Date:** 2026-11-27 · **PRD version:** v0.1

**Context.** The spreadsheet idea promised cross-silo data reconciliation, departmental KPI negotiation, closed-loop troubleshooting and UNS integration. The idea self-evaluation failed it on "one persona" and "one core job" ([self-evaluation.md](self-evaluation.md)).

**Options considered.** (a) Keep the broad "synchronized flow optimization" vision as the MVP. (b) Logistics-side only (ETA exceptions). (c) **Disruption → verified, costed recovery plan → approve → execute**, for the plant materials manager.

**Decision.** (c). KPI trade-offs survive as configurable *policy weights* inside ranking (US-009), not as a separate negotiation product.

**Trade-offs.** We defer multi-plant optimization, auto-execution and real integrations. The demo is less sweeping but credible in 6 weeks.

**Revisit trigger.** The MVP loop is demo-ready before week 5, which leaves room to pull P1 stories in.

---

### D-004: Deterministic verification and human approval gate
**Status:** Accepted · **Date:** 2026-11-27 · **PRD version:** v0.1

**Context.** In a plant, a confident but infeasible plan is worse than no plan. LLMs can produce plausible schedules that violate capacity or sequence rules.

**Options considered.** (a) LLM generates and judges plans. (b) LLM generates, and an LLM critic judges. (c) **LLM generates; a deterministic constraint solver judges feasibility; costs come only from rate cards and contracts; a human approves every write.**

**Decision.** (c). Autonomy expands later per playbook class only after launch thresholds are met.

**Rationale.** It separates creativity (LLM) from correctness (solver). It is auditable. It matches vendor guidance that "high-consequence actions require approval before execution" ([HiveMQ](https://www.hivemq.com/blog/unified-namespace-agentic-ai/)) and the market norm of "recommend; approve to release."

**Trade-offs.** More engineering (constraint modeling) and a slower path to "autonomous" claims.

**Revisit trigger.** After 3+ months in production, a playbook class shows ≥ 95% approve-as-is with zero safety incidents. That class becomes a candidate for auto-execute.

---

### D-005: North Star = time-to-approved-recovery-plan (TTARP)
**Status:** Accepted · **Date:** 2026-11-27 · **PRD version:** v0.1

**Options considered.** (a) Line-down minutes avoided. (b) Premium freight $ avoided. (c) **TTARP.**

**Decision.** (c) as North Star; (a) and (b) as primary outcome metrics.

**Rationale.** TTARP is directly controlled by the product, measurable from the first pilot week, and leads the money metrics, because faster decisions keep cheaper options available. Line-down minutes and freight depend on factors outside the product (supplier failures, OEM schedule changes) and are measured over quarters.

**Trade-offs.** TTARP could be gamed by fast but poor decisions, so it is paired with the feasibility guardrail and override tracking.

**Revisit trigger.** Pilot data shows TTARP improving while freight or line-down outcomes do not.

---

### D-006: Repo Markdown as the PRD's source of truth
**Status:** Accepted · **Date:** 2026-11-27 · **PRD version:** v0.1

**Options considered.** (a) Word .docx from the course template. (b) Claude Doc (inline comments, export to Word/PDF/Google Docs, no automatic GitHub sync; sharing outside an organization depends on account settings). (c) **Markdown in this repo.**

**Decision.** (c), with a .docx export on request for formal submission.

**Rationale.** Anyone can open a public repo link without an account. Git history shows how the product thinking evolved, which supports this log. Mermaid diagrams render on GitHub. The PRD lives next to the prototype code.

**Trade-offs.** Reviewers without GitHub accounts can't comment inline, and it is less polished than a formatted doc.

**Revisit trigger.** Course submission requires the template document format.

---

### D-007: First draft scope: Week 1 in full, Weeks 2–5 preliminary
**Status:** Accepted · **Date:** 2026-11-27 · **PRD version:** v0.1

**Options considered.** (a) Week 1 only. (b) **Week 1 in full plus outlines for Weeks 2–5.** (c) Full PRD now.

**Decision.** (b).

**Rationale.** The outlines show scalability thinking (roadmap, model choice, Responsible AI, pricing) for the pitch without front-loading work the later lessons will reshape.

**Revisit trigger.** None. Each week's lesson completes its section.

---

### D-008: Agent decomposition
**Status:** Accepted · **Date:** 2026-11-27 · **PRD version:** v0.1

**Options considered.** (a) A single agent with many tools. (b) **Specialized agents (intake, impact, planner, commercial, orchestrator, execution) plus a deterministic verifier tool and an offline learning loop.** (c) A fully decentralized agent swarm negotiating per department.

**Decision.** (b).

**Rationale.** Each agent has one job, a clear input/output contract and its own eval, which is what makes component-level risk assessment (Week 2) and evals (Week 3) possible. A central orchestrator keeps one accountable decision brief. The verifier is a tool, not an agent, because it must be deterministic. Option (c) is harder to evaluate and to explain to a plant manager.

**Trade-offs.** More inter-agent plumbing than a single agent, and less "emergent" than a swarm.

**Revisit trigger.** Evals show handoff losses between agents (context dropped) outweigh specialization benefits.

---

### D-009: Kill / pivot criteria
**Status:** Accepted · **Date:** 2026-11-27 · **PRD version:** v0.1

**Context.** The idea evaluation noted that kill criteria were missing. Key PRD numbers (baseline time-to-plan, cost per incident) are still assumptions.

**Decision.** The three criteria listed in the PRD's Assumptions section: median time-to-plan < 45 min → pivot to the costing step only; < 3/10 interviewees with a costly recent disruption → revisit *D-001*; no plant grants read-only access → rethink the data entry point.

**Rationale.** Pre-commits to the evidence that would change direction, so interview results drive decisions instead of confirming them.

**Revisit trigger.** Discovery interviews are complete. Record the outcome as a new entry.

---

### D-010: GTM wedge: shadow-mode design-partner pilots
**Status:** Accepted · **Date:** 2026-11-27 · **PRD version:** v0.1

**Context.** The idea evaluation flagged a missing user-acquisition and monetization plan.

**Options considered.** (a) Direct enterprise sales of a paid pilot. (b) **Free 90-day read-only shadow pilot at 2–3 plants, converting on measured results.** (c) Channel-first through platform marketplaces.

**Decision.** (b) first, then system integrators and platform agent ecosystems as channels.

**Rationale.** Shadow mode needs only read access, which lowers the trust barrier (*D-004*). It also produces the baseline data that replaces the PRD's assumptions and builds the decision→outcome library that is the core moat.

**Trade-offs.** No revenue during pilots, and it relies on partners investing engineering time.

**Revisit trigger.** Pilot plants decline to convert after 90 days despite hitting TTARP targets, which would mean the willingness-to-pay assumption is wrong.

---

### D-011: Build split into two tracks
**Status:** Superseded by *D-015* (2026-12-12) · **Date:** 2026-11-30 · **PRD version:** v0.1 · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md)

**Context.** The MVP is built by two people in 6 weeks. The split needs clear ownership, little waiting on each other, and a balanced share of risk.

**Options considered.** (a) Split by layer (back end vs front end): the agents sit on both sides, so ownership blurs. (b) Split by pipeline stage (detect/impact vs plan/execute): this creates a long serial dependency. (c) **Split at the deterministic/AI seam.** Track A owns synthetic data, the ontology, impact traversal, the solver and mock systems with execution tools. Track B owns intake, planner, commercial RAG, orchestrator, UI and evals.

**Decision (proposed).** (c), with JSON-schema interface contracts frozen in week 1 and stubs on both sides.

**Rationale.** It mirrors *D-004* (the LLM generates, deterministic tools decide), so each track can be tested on its own. The highest-risk AI component (planner) and the highest-risk trust component (execution) go to different owners.

**Trade-offs.** Integration risk is concentrated in week 5, mitigated by stubs and a smoke test from week 3. The orchestrator (Track B) depends on almost every Track A output.

**Revisit trigger.** Partner skills don't match the tracks, or integration slips past milestone M4.

### D-012: AI agent workflow: branches + PRs, Claude Code first, Codex on limits
**Status:** Accepted · **Date:** 2026-12-04 · **PRD version:** v0.1 (no PRD change) · **Detail:** [AGENTS.md](../AGENTS.md)

**Context.** Hermes is an always-on agent that runs on a personal VPS and is reached through Discord. It can now work on this repo from its own clone, using a GitHub token limited to this one repo. Its coding agents are Claude Code (Claude Pro plan) and the Codex CLI (ChatGPT Plus plan). Each plan has usage limits, and the Pro limit is likely to be hit first during long build sessions.

**Options considered.** (a) **Hermes edits the laptop copy directly** over the private link: this works only while the laptop is on, and changes land without review. (b) **Hermes pushes straight to `main`:** fastest, but there's no review point, and mistakes reach the source of truth. (c) **Branch + pull request, with Claude Code as the primary coding agent and Codex as fallback** when Claude Code reports a usage limit. Work in progress is committed before the handoff, so Codex continues from the branch.

**Decision.** (c). The rules live in [AGENTS.md](../AGENTS.md), which Hermes and Codex read and `CLAUDE.md` imports. `.claude/settings.json` lets headless Claude Code edit and run tests, but not push.

**Rationale.** Jing reviews every change before it reaches `main`, consistent with the human-approval principle in *D-004*. Work keeps going while Jing is away, and across Claude limit windows. Keeping the rules in the repo means they apply to every agent, not just to Hermes's memory.

**Trade-offs.** Codex and Hermes share the ChatGPT Plus allowance, so heavy fallback can pause Hermes itself. The two coding agents may differ in style within one PR. Each handoff is noted in the PR description.

**Revisit trigger.** Fallbacks happen more than about twice a week, which suggests a bigger Claude plan or a Codex-first split. Or reviewing PRs becomes the bottleneck.

---

### D-013: Virtual plant v0.1 review slice before any simulator
**Status:** Accepted (Jing, 2026-12-12) · **Date:** 2026-12-04 · **PRD version:** v0.1 (no PRD change) · **Detail:** [docs/virtual-plant.md](virtual-plant.md), [plant/virtual-plant.json](../plant/virtual-plant.json)

**Context.** Track A1 (*D-011*) needs a synthetic plant that both tracks can build against. Building a simulator, mock services or agents on an unreviewed plant model would freeze wrong contracts.

**Options considered.** (a) **Build the full A1 generator now** (about 30 parts, 2 OEMs, 2-day sequence, seeded variants): most coverage, but a large unreviewed surface. (b) **Static, hand-worked review slice first:** one fictional seating plant, two parallel cells, three released LH seat-module SKUs, one OEM, one 36-slot JIS shipment, worked S1 (Cell A down) and a separate S2 (inbound ETA risk), with stdlib tests. (c) Start from a vendor or public sample dataset: realistic, but no JIS seat sequence, and licensing and fit are unclear.

**Decision.** (b). The fixture keeps the original OEM sequence unchanged, balances material (`on_hand = quarantine + reserved + available`), counts modules only after controlled quality release, and treats a TMS ETA as a forecast, not stock. System ownership, conflict priority and the read-only UNS contract (timestamp, quality, freshness, idempotency) are explicit. FlowState writes nothing at review stage. Phase 2 (simulator, mock MES/WMS/TMS/EDI, broker, agents) stays blocked until review.

**Rationale.** It applies *D-004* to the data layer: hand-checked arithmetic and deterministic rules are reviewable before any LLM or solver depends on them. One small slice can be reviewed in one sitting.

**Trade-offs.** It covers less than the A1 target (LH only, one OEM, one shipment, no clock), so A1 is still open. S1 and S2 combined are not modelled. All prices and contract terms are illustrative and say nothing about willingness to pay.

**Revisit trigger.** 2026-12-04 review by Jing: accept, amend, or supersede. Also reopen if a design-partner plant's real system ownership or conflict rules differ from the fixture's.

---

### D-014: Review artifacts for gated follow-on cases and demo acceptance (no simulator)
**Status:** Accepted (Jing, 2026-12-12) · **Date:** 2026-12-05 · **PRD version:** v0.2 · **Detail:** [docs/virtual-plant.md](virtual-plant.md) §7a–7c, [plant/review-cases.json](../plant/review-cases.json), [docs/review-storyboard.html](review-storyboard.html), PRD "Demo scope gate and acceptance tests", PROJECT-PLAN §3a

**Context.** Reviewing the *D-013* slice raised two gaps. First, more realistic recovery cases were wanted: a delivered lot that fails receiving, and a staffing conflict with both cells healthy. Second, the demo needed a beginner-friendly opening and testable acceptance criteria. Jing approved updating documentation and static representations only. *D-013* stays as written; its S1 and S2 values, tests and phase 2 block are unchanged.

**Options considered.** (a) **Start the simulator and mock services now**, with S3/S4 as live scenarios: the most realistic demo, but it builds on an unreviewed plant model and breaks the *D-013* gate. (b) **Add S3/S4 straight into the MVP scope**: more coverage, but it dilutes the one-loop MVP (*D-003*) and risks S1 not finishing. (c) **Static review artifacts only:** a separate S3/S4 fixture with hand-worked times and stdlib tests, PRD/plan acceptance tests that gate S3/S4 behind S1, two backlog cases written down but not built, and a static offline storyboard of the demo flow.

**Decision.** (c). S3 (`S3-LOT-FAILS-RECEIVING`) and S4 (`S4-ROSTER-DOUBLE-BOOKING`) are demo follow-ons, each independent on the 08:00 snapshot, keeping exactly 2 cells and 3 SKUs with no simultaneous incidents. They are built only after S1 passes AT-01 to AT-07. The MVP stays S1 + inbound delay. Supplier cancellation (recovery only from an approved alternate source or a released transfer) and an OEM-confirmed release revision are backlog: documented, not built, not tested. The demo must open with "Meet the plant", have a single Start control, and keep the same map and countdown in the live view. The agent swimlane order is fixed, and external messages are drafts only. In S4, FlowState only recommends: no PLC writes, and the staffing move needs production supervisor approval as well as the materials manager's plan approval.

**Rationale.** It keeps *D-004* intact (the solver and hand-checked arithmetic decide; people approve) and the *D-013* gate. Tests recompute every S3/S4 time and check, so the cases can be reviewed in one sitting before any code depends on them. The beginner overview addresses the risk that a first-time viewer can't follow a JIS outage without seeing the plant first.

**Trade-offs.** More review material before any running software. The storyboard is a static preview and may drift from the eventual UI. S3/S4 assume an off-site overflow warehouse and roster/qualification records that aren't in the A1 data model yet. A simulator needs separate scope and go-ahead.

**Revisit trigger.** Jing accepts, amends or rejects this entry. Also reopen if S1 doesn't pass AT-01 to AT-07 by milestone M4 (then drop S3/S4 from the demo), or if a design partner's receiving or staffing rules differ from the fixture.

---

### D-015: One sequential build track, and a replayable demo that starts from a normal plant
**Status:** Accepted (Jing, 2026-12-12) · **Date:** 2026-12-05 · **PRD version:** v0.3 · **Supersedes:** *D-011* · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v0.3, PRD "Demo scope gate and acceptance tests" (AT-01, AT-02, AT-12 to AT-16), [docs/virtual-plant.md](virtual-plant.md) §6a, [docs/review-storyboard.html](review-storyboard.html)

**Context.** *D-011* split the build into two parallel tracks for two partners. The work is actually done by one reviewer (Jing), one coordinator (Hermes) and one coding agent (Claude Code, with Codex as fallback, *D-012*), so parallel tracks and partner assignments no longer fit. Separately, the *D-014* storyboard opened with Cell A already down and the S1 slots already labelled blocked. That lets a demo, or an agent, read the answer from the starting data instead of deriving it. Jing approved this design adjustment as docs-only. Nothing here changes code, tests or fixtures, or approves a simulator.

**Options considered.**
- (a) **Keep *D-011*'s two tracks.** It assumes a second partner who isn't there, and its parallel timeline hides the order that comparisons need.
- (b) **Build the full MAS first, then evaluate.** This is the fastest route to a demo, but there's no baseline. Nobody could tell whether the agents, or the graph, add anything.
- (c) **One sequential track, changing one thing per step.** The order is: review gate with an explicit simulator go-ahead → replayable simulation → eval harness with a scripted no-agent baseline → one agent → minimal MAS → MAS + knowledge graph → isolated Agent Zero audit, then an optional same-eval comparison. The demo opens on a normal plant, and the incident is injected only by an explicit click.

**Decision.** (c).
- **Roles.** Jing reviews and approves. Hermes coordinates delivery. Claude Code edits. Claude acts as development chief of staff, outside the runtime. The runtime orchestrator owns the incident.
- **Comparisons.** Every comparison uses the same scenarios, initial state, tools and evals. Outside-plant ETA and customer-order records use shared IDs from the simulator's initial feeds onward; the knowledge graph comes only in its own step.
- **Demo start.** The demo opens at 08:00 with the clock frozen, in the normal pre-incident state, with event-derived synthetic baseline evidence. Clicking "Start incident" injects the raw Cell A down event and releases the clock.
- **Derived impact.** The 12 premium slots on `SHP-0920` are derived from authoritative records by deterministic rules, with no AI and no pre-set risk label.
- **Replays.** No-fault, recovery and no-action runs replay from the same state; the no-fault eval run starts its clock programmatically (or through a separate eval control), not by leaving the demo on its frozen screen. Event timing is deterministic, events are ordered by (time, seq) with a stable sequence number as tie-breaker, and a decision as of *t* uses only records with event time ≤ *t* that were available (ingested) by *t*. Run outcomes are acceptance targets, not validated results.
- **Separate records.** The recurring dock cutoff template is kept apart from the confirmed, versioned daily order; 09:20 is a dock readiness and loading cutoff, not the actual departure. Cutoff, readiness, departure and full on-time fulfilment are separate fields. History distinguishes late, incomplete fulfilment and missing outcome data. What was known when, recommendations, approvals and outcomes are distinct records.
- **Unchanged.** Two cells and 3 SKUs, the S1 numbers, the MVP scope, the contracts, S2 as a separate case, and S3/S4 gated.

**Rationale.** It keeps *D-004* intact: the solver decides feasibility, and a person approves every write. A scripted baseline and one-change-per-step comparisons make each layer's value measurable instead of assumed. Starting from a normal state, with no labels, tests whether FlowState can find the impact itself, which is the job a materials manager would pay for. Deterministic replay makes demos and evals repeatable.

**Trade-offs.** A sequential track is slower to a full MAS demo than building it straight away, and steps 3, 5 and 6 add eval work. The replay design adds record types (`DockCutoffTemplate`, `CustomerOrderVersion`, `KnowledgeSnapshot`, `ShipmentOutcome`) that the fixture doesn't have yet. The fixture's `BLOCKED_CELL_A` status is now read as the expected output, not an input, until a later, approved fixture change. The earlier larger plant-data target becomes a later eval-set extension.

**Revisit trigger.** Jing accepts, amends or rejects this entry. If accepted, *D-011* gets marked "Superseded by D-015" in a follow-up change. Also reopen if the simulator go-ahead is refused, if the scripted baseline already meets the demo targets (so the agents add nothing measurable), or if the Agent Zero audit finds risks that rule out comparing it.

---

### D-016: Line A go-ahead only, a mandatory trace step, and locally built evals
**Status:** Accepted (Jing, 2026-12-12) · **Date:** 2026-12-12 · **PRD version:** v0.3 (no PRD change) · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v0.4 §3, §4a, §4b

**Context.** Jing explicitly approved the storyboard and the virtual plant, then authorized **Line A (S1, Cell A down) simulation only**. That did not authorize the S2 replay, agents or the MAS. A usable S1 replay CLI and its tests now exist on branch `hermes/line-a-simulation`; review and merge are pending. Jing's follow-up feedback raised three gaps in the v0.3 plan: no run traces to score from, no stated eval approach, and an open question about using an external LLM-based grader. This is a docs-only change: no code, tests, fixtures, README or PRD change. *D-013*, *D-014* and *D-015* stay as written.

**Options considered.**
- **Traces.** (a) No trace system; score final outputs only: least work, but comparisons can't show where a run failed or whether a write had an approval. (b) Adopt OpenTelemetry as the required format: standard tooling, but adds a dependency and a collector before anything is scored. (c) **A mandatory local JSONL trace step right after the replay, with OpenTelemetry export optional.**
- **Evals.** (a) Use Microsoft Foundry built-in evaluators: quick to start, but ties the scorecard to a platform and its generic metrics. (b) Let an LLM grader score everything: one mechanism, but it would grade things code can check exactly. (c) **Locally built Python scorecards with human-labelled held-out examples; objective code/solver checks kept separate from subjective wording and evidence checks.**
- **External grader.** (a) Adopt TypeSafe Jev as a step gate. (b) Ignore it. (c) **Allow an optional offline comparison after human-labelled traces exist, never as a dependency or gate.**

**Decision.** Option (c) in each case.
- **Scope of the go-ahead.** Step 0 is done for Line A only. The S1 replay is implemented on a branch, pending review and merge. The S2 replay, the trace system build, the eval harness, agents, the MAS, the graph and Agent Zero each need their own go-ahead.
- **Order.** S1 replay → mandatory local trace system → eval harness, S1 first. S2 reproduction stays an original MVP requirement, separately authorized, and does not block S1 trace or eval work.
- **Trace step.** A new numbered, mandatory **step 2** sits immediately after the replay and before the eval harness. Traces are versioned local JSONL with trace, span and parent span IDs; scenario and run IDs; simulated event time and available-at time; stable ordering; tool calls and evidence IDs; solver verdicts and binding constraints; decisions, with approvals linked to writes; sanitized errors; no hidden reasoning or secrets; and the final outcome with explicit pass, fail and skip semantics (abstentions recorded separately). Trace hooks are designed while the replay is built. OpenTelemetry export is optional, never required.
- **Renumbering.** v0.3 steps 2–6 become steps 3–7. Their content and gates mean the same; for example, the S3/S4 gate "step 4 or later" now reads "step 5 or later".
- **Evals.** Local Python scorecards and human-labelled held-out examples; no Microsoft Foundry built-ins. Objective checks (determinism, leakage, recall, F1, solver verdicts, citations, approval-linked writes) are code. Subjective checks (brief wording, evidence quality) use a rubric and human labels and are reported separately.
- **TypeSafe Jev.** Opt-in, offline evaluation of stored synthetic outputs, on subjective checks only, after human-labelled traces exist. It is not a local or deterministic judge; it may use a hosted API only if that use is explicitly authorized. If tried, it is compared with the human labels and a simpler baseline grader on false passes, false fails and abstentions; disagreements get human review; version, cost and latency are recorded.
- **Plan vs implementation.** The plan marks each step's status. Only the S1 replay is implemented (on a branch, review pending); everything else is planned, not implemented.
- **S1 sensitivity options.** The +7 min branch lists options only (departure hold, hot-shot split, partial shipment). Each needs an explicit OEM exception that nobody has granted; no partial-loading pattern is approved.

**Rationale.** It extends *D-004* to evaluation: deterministic code decides what can be checked deterministically, and people are the reference for the rest. Traces make the one-change-per-step comparisons in *D-015* inspectable rather than outcome-only, and approval-linked writes make "no write without approval" testable from the record. Local, versioned formats keep evals reproducible and free of platform lock-in. Holding back the S2 replay and the agents keeps the work inside what Jing authorized.

**Trade-offs.** A trace step delays the eval harness and baseline. Human labelling costs Jing's time and limits how many held-out examples there are. Without OpenTelemetry by default, standard trace viewers aren't available until someone writes an exporter. Renumbering means older text (*D-015*, earlier plan versions) uses the old step numbers.

**Revisit trigger.** Jing accepts, amends or rejects this entry. Also reopen if Jing extends the go-ahead beyond Line A; if trace overhead makes the replay miss its determinism or timing tests; if human labelling can't keep up with the held-out set; or if an offline grader comparison shows agreement with human labels high enough to justify a larger role, which would need its own decision.

---

### D-017: Typed tools before the first agent; graph and MCP behind them
**Status:** Proposed (pending Jing's review) · **Date:** 2026-12-12 · **PRD version:** v0.3 (no PRD change) · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v0.5 §3, §4c, §7, §8

**Context.** The v0.4 plan says the baseline, the single agent and the MAS use "the same tools", but no step defines or tests those tools. Without one, tools could be shaped around the first LLM agent, and the comparisons in *D-015* would change two things at once. Jing asked for an explicit tool milestone, and for a clear position on where the knowledge graph and MCP fit. This is a docs-only change: no code, tests, fixtures or PRD change, and no runtime work is approved. *D-015* and *D-016* stay as written.

**Options considered.**
- **Tools.** (a) Let each caller define its own tools as it is built: least up-front work, but the baseline, agent and MAS would not share tools, which confounds comparisons. (b) Adopt an agent framework's tool format or MCP from the start: standard interface, but it adds a transport and dependencies before the tool semantics are known. (c) **A substep after the S1 trace and eval foundations and before the first LLM agent: minimal typed tools as normal Python functions, built for the no-agent baseline and contract-tested before any caller is enabled.**
- **Graph.** (a) Expose the graph as a free-form query tool: flexible, but unbounded, hard to evaluate and a route around the contracts. (b) Make the graph its own agent: adds a handoff with no clear owner of the answer. (c) **Graph only at the existing MAS + graph step, as a backend behind bounded read-only tools.**
- **MCP.** (a) Use MCP as the default transport now. (b) Rule it out. (c) **A planned optional transport adapter once tool semantics stabilize; direct calls stay the default.**

**Decision (proposed).** Option (c) in each case.
- **Step 3a.** A typed tool substep inside step 3, with no renumbering: eval harness → typed tools → scripted baseline scorecard. It must pass before step 4.
- **Draft catalog.** A role-to-tool catalog with illustrative inputs, outputs and permissions, e.g. shipment status (`as_of`), impact traversal (`as_of`), the deterministic recovery solver, and optional cost lookup. Approvals and the write path are kept separate and are not agent tools.
- **Tool rules.** Contract tests pass before any caller is enabled. Every call records trace IDs, evidence IDs and data freshness; missing and unknown values are explicit; every tool is read-only and side-effect-free. The same tools and evals serve the scripted, single-agent and MAS comparisons.
- **Graph (step 6).** A backend behind bounded read-only tools, not a tool or an agent. The impact worker is the primary user (disruption → parts, seats/slots, racks, shipments, commitments). The Recovery Planner is an optional secondary user, for candidate alternate routes or released sources only after validated impact; the solver still decides. The orchestrator delegates and consumes evidence. No free-form database query and no direct write.
- **MCP.** An optional transport adapter after the tool semantics stabilize, aligned with the isolated external-client trial (step 7) if compatible. Direct calls remain the default before that. Adapter parity is tested on the same synthetic fixtures, `as_of` and trace context; no credentials and no writes go through it.

**Rationale.** It extends *D-004* to the tool boundary: agents choose which tools to call, but every fact comes from deterministic, read-only, tested functions with evidence, and feasibility still comes from the solver. One shared, contract-tested tool set keeps the *D-015* comparisons to one change per step and makes the traces from *D-016* comparable across callers. Keeping the graph and MCP behind the same contracts means each is an incremental, testable change rather than a new path to the data.

**Trade-offs.** Step 3 gets longer, and the baseline waits on the tool contract tests. A draft catalog may need revision once the first agent uses it. Bounded tools are less flexible than free-form queries, so some questions may need a new tool and a reviewed PR. Delaying MCP means external clients can't use the tools until the adapter exists.

**Revisit trigger.** Jing accepts, amends or rejects this entry. Also reopen if the scripted baseline needs a tool that can't be made read-only; if step 4 or 5 evals show the bounded tools blocking correct answers; if graph-backed tools can't match their non-graph contracts; or if the step 7 trial shows MCP is incompatible or unnecessary.

---

### D-018: One demo app with four trace-driven views, privately hosted on the existing VPS
**Status:** Proposed (pending Jing's review) · **Date:** 2026-12-12 · **PRD version:** v0.3 (no PRD change) · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v0.6 §3, §4d, §7, §8

**Context.** The plan names a UI only as an open default ("simple Python web UI"). It does not say what the demo shows, how the multi-agent work becomes visible without faking it, where eval results appear, or where the app runs. The *D-014* storyboard and *D-015* demo rules (Meet the plant, normal 08:00 start, map and countdown continuity) need a concrete home, and the traces and scorecards from *D-016* need a way to be inspected. Jing asked for a visual demo plan and a hosting plan. This is a docs-only change: no code, tests, fixtures, PRD change, deployment or provisioning. Steps, gates, scopes and the optional MCP plan (*D-017*) stay as written; *D-013* to *D-017* are unchanged.

**Options considered.**
- **App shape.** (a) Separate apps for operations, agents and evals: simpler each, but runs and timelines drift apart. (b) One screen with everything: crowded and hard to follow for a first-time viewer. (c) **One app, four views (Operations main; MAS; Raw trace explorer; Eval Results as a separate tab outside the required demo), sharing one run ID and one timeline.**
- **MAS visualization.** (a) A scripted animation of the intended flow: polished, but it shows what should happen, not what did. (b) Show model reasoning: vivid, but it exposes hidden reasoning that traces deliberately exclude (*D-016*). (c) **Animate only the handoffs recorded in the runtime trace, label scripted runs, and wait at the approval node.**
- **Eval display.** (a) Score in the browser: convenient, but a second scoring path that can disagree with the harness. (b) **Read the local versioned scorecards and link each result to its trace.**
- **Hosting.** (a) A new cloud host or managed platform: more setup, cost and accounts. (b) A public deployment on the VPS: easy to share, but exposes traces and services. (c) **The existing Hostinger VPS, private first, one authenticated HTTPS ingress only if needed, an isolated service account and internal-only services; nothing deployed until authorized.**
- **Live updates.** (a) A message broker (e.g. MQTT) from the start. (b) **A simple browser client with optional SSE; no broker initially.**

**Decision (proposed).** Option (c), (c), (b), (c) and (b) respectively.
- **Operations (main view).** Meet the Plant; a two-line floor map; the 09:20 dock readiness and loading cutoff; shipment readiness; released versus held stock; the as-of time and freshness; the operator approval card; and an expandable simulated UNS viewer (topic, payload, source time, ingest time, freshness).
- **MAS view.** An org chart with the orchestrator, workers, solver and human visually distinct; Sense → Know → Act animated from actual runtime trace handoffs, not canned and not internal reasoning; scripted runs labelled; the animation waits at approval.
- **Raw trace explorer.** Run, span and phase filters; an event timeline; sanitized JSON and evidence; reduced motion and playback controls.
- **Eval Results.** A separate tab in the same app, outside the required main demo, with an optional compact closing result. It consumes local versioned scorecards (no browser scoring), compares baseline, one agent, MAS and MAS + graph as each is built on the same fixtures and versions, shows fail, pass and skip, and links to traces.
- **Staging.** Operations and the synthetic UNS viewer come first, as a thin S1 web slice, only after the trace system is stable and with a separate approval. The trace explorer follows the trace emitter; the Eval Results tab follows real scorecards; the MAS view follows real MAS handoffs. No step or gate changes.
- **Hosting.** The existing VPS houses the app, backend, replay, mock feeds, trace artifacts, and the eval runner and results. Private first; one authenticated HTTPS ingress only if needed, or private access; an isolated service account; internal storage and services. No public trace store or broker, no live plant, no vault or secrets. LLM API use is configured separately. No deployment or provisioning now.
- **Acceptance checks.** Trace-linked handoffs and results; deterministic reconciliation with the replay; no writes before approval; keyboard and reduced-motion support; explicit paused, stale and failed states; and a secured deployment smoke test once deployment is authorized.

**Rationale.** It extends *D-004* and *D-016* to the screen: the app displays what the solver, the replay, the traces and the scorecards produced, and never invents or recomputes it. A first-time viewer sees the plant first (*D-014*, *D-015*), and the MAS view shows real handoffs, so the demo can't overstate what the agents did. Keeping evals in a separate tab keeps the main demo short while making the one-change-per-step comparisons (*D-015*) visible. Reusing the existing VPS privately adds no new platform and keeps synthetic traces off the public internet.

**Trade-offs.** Four views are more front-end work than one screen, and the MAS view can't be shown until step 5, so early demos have no agent animation. Trace-driven animation is less polished than a scripted one. A private-first host makes sharing the demo harder until an authenticated ingress is approved. Running the app on the same VPS as Hermes shares its resources and needs careful account isolation. Dropping the Streamlit default means a small backend and browser client must be written.

**Revisit trigger.** Jing accepts, amends or rejects this entry. Also reopen if the VPS can't isolate the app from Hermes or can't carry the app and eval runner together; if the demo must be shared publicly; if trace volume or live updates need a broker; if the MAS view can't be driven from trace spans alone; or if the course requires a different hosting platform.

---

### D-019: First private browser review: a live simulated UNS stream and operations dashboard
**Status:** Proposed (pending Jing's review) · **Date:** 2026-12-12 · **PRD version:** v0.3 (no PRD change) · **Amends:** *D-018* staging of the Operations view only · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v0.7 §3, §4d, §4e, §7, §8

**Context.** *D-018* stages the Operations view after the step 2 trace system is stable, so Jing would see nothing running in a browser until well into step 2. Jing wants an earlier, private look at the S1 plant behaving live, but without a fake demo (static JSON or a canned animation), without claiming an MQTT broker that doesn't exist, and without weakening the trace and eval gates. This is a docs-only change: no code, tests, fixtures, PRD change, deployment or provisioning. *D-013* to *D-018* stay as written.

**Options considered.**
- **Timing.** (a) Keep *D-018*: the first browser review waits for the full trace system. (b) Build the full Operations view now, before any event contract: fast, but it freezes an ad-hoc message format. (c) **A thin review slice after a minimal event/trace contract and before the full trace system, trace explorer, evals and MAS, with all existing gates kept.**
- **Feed.** (a) A static JSON file or a canned browser animation: easy, but shows a story, not a run. (b) A real MQTT broker now: realistic, but more infrastructure and exposure on the VPS. (c) **The existing S1 replay publishing server-side into a simulated UNS as its replay clock advances, delivered to the browser over SSE, labelled simulated, no MQTT claimed.**
- **Robustness.** (a) Best-effort live updates only. (b) **Shared run ID and ordered cursor, snapshot-then-resume on reconnect, idempotent counts, and explicit paused, stale and degraded states.**

**Decision (proposed).** (c), (c) and (b).
- **Placement.** A new step 2a inside step 2, no renumbering and no gate change. Passing it doesn't satisfy the step 2 gate or open step 3; full traces remain mandatory before evals.
- **Contract.** The virtual-plant §9 UNS envelope plus `run_id` and a strictly increasing `cursor`; `source_ts` is simulated event time, `ingest_ts` simulated availability; topics under `lss/port-alder/` as in the plant docs, subscription `lss/port-alder/#`, no command topics.
- **Runs.** Frozen, healthy 08:00 initial state for Cells A and B; an enabled steady-state no-fault path; an explicit disruption start with no action, scripted approval at 08:20, or scripted approval with +7 min delay; pause and reset (new `run_id`).
- **Dashboard.** Default view for the materials manager / flow operator: Meet the plant, two-line map with statuses, work remaining and at risk, order and rack progress vs 36 due, 09:20 cutoff and slack, released vs held as available in the data, alerts with action and owner context, and an expandable live feed. Same events and simulated clock everywhere; simulated time and wall-clock arrival shown separately; missing or stale data never shown as healthy; no fake KPIs; no writes.
- **Checks.** Healthy no-fault; Cell A stops with 12 at risk; Cell B progress; no action vs scripted approval (ready 09:14) vs late (09:21); reconnect without duplicate counts; pause, reset and stale states. Numbers must match the replay CLI for the same run.
- **Approvals.** Build and private VPS deployment are separate go-aheads. Nothing is deployed now.

**Rationale.** It keeps *D-004* and *D-018*'s "views read, never invent" rule: every number on screen comes from the deterministic replay as it streams, and the browser writes nothing. A minimal contract first means the slice and the later trace system share one message shape instead of two. Seeing the plant run early lets Jing catch modelling or display problems before the trace and eval work builds on them.

**Trade-offs.** UI work moves earlier and competes with the trace system for build time. A server-side simulated UNS and SSE is less realistic than MQTT, and a later broker would need an adapter. Reconnect and staleness handling add work to a "thin" slice. The slice has no approval card, so the human decision is shown only as a scripted run input until a later step.

**Revisit trigger.** Jing accepts, amends or rejects this entry. Also reopen if the minimal contract has to change materially when the full trace system is built; if SSE can't deliver reliable resume on the VPS; if the review needs a real broker or an interactive approval; or if the slice starts delaying the step 2 gate.

---

### D-020: A Tier 2 supplier-lot hold scenario as a cross-company comparison gate
**Status:** Accepted (Jing approved the plan and the deterministic Tier 2 simulation, 2026-12-13) · **Date:** 2026-12-13 · **PRD version:** v0.3 (no PRD change) · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v0.8 §3, §4f, §7, §8; [README.md](../README.md); [plant/tier2_replay.py](../plant/tier2_replay.py), [plant/tier2-supplier-hold.json](../plant/tier2-supplier-hold.json)

**Context.** S1 (Cell A down) and S2 (inbound delay) both stay inside one company: the facts are in the plant's own records. The plan's later comparisons (*D-015*: baseline → one agent → MAS → MAS + graph) would then judge the MAS and the graph only on cases where linking evidence across companies never comes up. That is the case where a graph-backed impact tool (*D-017*) should matter most. Jing explicitly approved the plan and a deterministic Tier 2 simulation. That simulation is now built on branch `hermes/tier2-supply-replay`: a stdlib replay, a CLI, tests, and a point-in-time browser review at `/tier2`. The base S1 preview (*D-019*) is on its review branch `hermes/line-a-browser-preview` (commit `7c06004`), not on `main`, and that exact commit is privately deployed on the VPS. The S1 replay CLI is on `main`. This entry changes docs only: no PRD edit, and no change to *D-001* to *D-019*.

**Options considered.**
- **Scenario role.** (a) Extend S2 into a Tier 2 case: reuses an MVP scenario, but changes S2's numbers and scope. (b) Replace S1 or S2 with the Tier 2 case: more realistic, but drops the agreed MVP scenarios. (c) **An independent, additive T2 scenario with its own synthetic fixture, used as a comparison gate.**
- **Gate placement.** (a) A new numbered step that every later step must pass: stronger, but it changes the trace and agent gates. (b) No gate, just an optional extra case: easy to skip when results look good on S1. (c) **No step-gate change. Instead, a condition on judging: step 5 (MAS) and step 6 (MAS + graph) conclusions are drawn only after T2 has been run through the same evals.**
- **Browser review.** (a) Stream T2 as a live simulated UNS like S1: realistic, but adds a second live session and clock. (b) No browser view: the CLI only. (c) **An interactive, stateless point-in-time review: pick an option and an as-of time, and see only what was available then.**

**Decision.** (c), (c) and (c).
- **Scenario.** `T2_supplier_hold`, independent of `plant/virtual-plant.json` and of Line A, and additive to S1 and S2. A Tier 2 hold notice (09:00, ingested 09:05) names only its own lot. A Tier 1 lot confirmation (09:12, ingested 09:15) links it to the local inbound lot and ASN. The impact (shortage 8) is derived at 09:15, citing both messages. A scripted approval comes at 09:30. Parts count only once kitted. The need-by checkpoint is 12:00 and the shipment cutoff 13:00.
- **Two plants.** Local plant: 12 needed by 12:00, with 4 released and an inbound lot of 8 that is now held. Donor plant: 12 released against its own commitment of 8, leaving a spare of 4. Both commitments are scored as met or short.
- **Measured outputs** (default 09:30 approval; asserted by the T2 tests and printed by the CLI):
  - `full_transfer`: local met, donor short 4, $600
  - `spare_transfer`: local short 4, donor met, $500
  - `express_replacement`: both met, kitted 11:55, approval deadline 09:35, $3,320
  - `wait`: local short 8, donor met, $0
- **As-of rule.** Every view uses only events whose event time and available-at time are both ≤ as-of. Before 09:15, impact, lot, ASN, shipments and results are `unknown`. Met/short and cost appear only at 12:00.
- **Synthetic fixture.** Declared inputs only. All IDs, sites and rate cards are invented and the prices are illustrative. Every outcome is derived, not stored.
- **Scope limits.** No Tier 3, no full shift (09:00–13:00 only), no agents, LLM, graph, external API, broker or writes. The approval is scripted.
- **Browser.** `/tier2` with `GET /api/tier2` is a point-in-time replay review computed on request. It is **not live UNS** for this scenario: no SSE, no replay clock, no shared state with the Line A session.
- **Calculator vs solver.** The replay is a deterministic calculator (lead-time arithmetic, pickup windows, quantity rules), not the solver. Once step 3a tools exist, T2 feasibility comes from the deterministic solver behind `verify_recovery_option` (*D-004*, *D-017*). The calculator's outputs become reference expectations for the solver and evals.
- **Gates unchanged.** The step 2 trace gate, step 2a, steps 3/3a and the agent, MAS and graph gates (steps 4–6) stay as written. T2 opens no step and satisfies none.
- **Deployment.** The base S1 preview stays privately deployed. The changed version (with `/tier2`) is **not deployed**, and this decision approves no deployment of it. That needs Jing's separate go-ahead.

**Rationale.** It applies *D-004* to a cross-company case: deterministic code derives every number from cited, time-stamped evidence, and nothing is labelled in advance. It keeps the *D-015* comparisons honest. The MAS and the graph must show value on the case built to need them, on the same fixture and evals as everything else, rather than being judged on S1 alone. Keeping T2 additive and gate-neutral protects the MVP scope (*D-003*) and the trace-first order (*D-016*). A stateless point-in-time view lets Jing check the no-leakage rule minute by minute without a second live session.

**Trade-offs.** One more scenario to trace and evaluate before step 5 and step 6 results count, which adds eval work and delays those conclusions. The calculator and the later solver could disagree; any difference has to be resolved before T2 is used as a reference. A fixed, synthetic case risks overfitting the agents and the graph to it; it covers one hold pattern, one part and two plants only. A point-in-time view shows less "live" behaviour than the S1 stream. Running two preview modes on one server needs care so that neither affects the other.

**Revisit trigger.** Reopen if the step 3a solver can't reproduce the four measured outcomes on this fixture; if the T2 evals can't be scored from traces like S1's; if a design partner's Tier 2 notice and Tier 1 confirmation flow differs materially (for example, the notice names the Tier 1 lot directly, or a Tier 3 source is involved); if Jing wants T2 streamed live or deployed; or if T2 starts delaying the S1 trace and eval work.

---

### D-021: One shared world and clock for the browser operations review
**Status:** Accepted (Jing approved the scope in Discord) · **Date:** 2026-12-13 · **PRD version:** v0.3 (no PRD change) · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v0.9 §4g

**Context.** The S1 browser replay and the point-in-time Tier 2 review use separate fixtures and timelines. Reviewing disruptions together requires a common baseline with both lines, explicit work orders, loads, and supplier evidence.

**Options considered.**

- Continue reviewing the standalone cases with separate clocks.
- Add a streamed Tier 2 session beside the S1 replay.
- Use one deterministic world with one clock and explicit disruption and response choices.

**Decision.** Use the shared world as the default loopback dashboard at `/`. Both lines advance in the synthetic 08:00–17:00 demo window. Work orders link each line to its outbound load. The Tier 2 hold affects Line A after the Tier 1 confirmation establishes the link. At decision time each candidate forecast states its assumed approval time. A scripted approval and its own forecast appear only when its event is visible. The original S1 and T2 previews and replays serve regression checks. D-020's cross-company comparison requirement and the existing build gates apply. Deployment requires separate approval.

**Rationale.** A common baseline makes the normal, fault, delay and supply response paths comparable. Independent Line B output shows whether the effects stay on Line A. The separate forecast and approval times make it possible to inspect what the operator could know at each point.

| Path | Line A stopped (min) | Outbound ready | 15:30 cutoff | Units unfinished at 17:00 |
|---|---:|---|---|---:|
| Normal | 0 | 15:20 | Met | 0 |
| Line A equipment fault | 300 | — | Missed | 90 |
| Primary trailer delay | 45 | 16:05 | Missed | 0 |
| Tier 2 hold, wait | 270 | — | Missed | 75 |
| Tier 2 hold, regular | 90 | 16:50 | Missed | 0 |
| Tier 2 hold, express | 0 | 15:20 | Met | 0 |
| Tier 2 hold, sister spare | 210 | — | Missed | 45 |

Line B completes all 90 modules at 11:30 and stages its load at 11:50 for the 12:00 cutoff on all seven paths. With the scripted 10:00 express approval, parts become usable at 12:10. The 09:45 decision-time forecast assumes immediate approval and estimates 11:55. The express deadlines are 10:20 for no line stop and 10:30 for on-time staging. The sister shuttle moves 30 spare parts and preserves the donor's 40-part commitment.

**Trade-offs.** The shared fixture introduces a distinct set of synthetic timings and quantities, so the standalone cases remain useful as regression references. The browser replay adds a snapshot and cursor contract to maintain alongside those cases.

**Revisit trigger.** Reopen if new review cases need interactions between both lines, if the trace contract cannot preserve the replay's point-in-time evidence, or if the step 3a solver disagrees with the deterministic reference outcomes.

---

### D-022: Shared-world simulation only; standalone previews retired from the current tree
**Status:** Accepted (Jing asked to keep only the shared-world simulation) · **Date:** 2026-12-13 · **PRD version:** v0.3 (no PRD change) · **Supersedes:** *D-021* only in its retention of the standalone S1 and T2 previews and replays for regression checks; the rest of *D-021* stands · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v0.10; [README.md](../README.md)

**Context.** *D-021* made the shared world the default browser review and kept the standalone S1 Line A preview (`/line-a`, `/index.html`), the Tier 2 point-in-time review (`/tier2`), their APIs and SSE stream, and the `line_a_replay` and `tier2_replay` CLIs runnable as regression references. That left three simulations, two extra API surfaces and a legacy session in one server, plus navigation from the shared-world page to the retired views. Jing asked to keep only the shared-world simulation.

**Options considered.**
- Keep the standalone previews and CLIs as regression references (*D-021* as written).
- Hide the navigation only, and keep the standalone code and routes runnable.
- Remove the standalone runtime code, routes, assets and dedicated runtime tests from the current tree, and rely on git history for them.

**Decision.** Remove them. The preview server runs one `WorldSession`. It keeps its module name, `plant.line_a_server`, so existing launch commands still work. GET requests for old page bookmarks (`/line-a`, `/index.html`, `/tier2`) redirect with 301 to `/`. The old API paths (`/api/state`, `/api/meta`, `/api/stream`, `POST /api/control`, `/api/tier2`) and the retired page scripts return 404. The shared-world page has no links to the retired views. The `ResumeError` class and generic test helpers move out of the retired modules. These stay: the historical fixtures (`plant/virtual-plant.json`, `plant/review-cases.json`, `plant/tier2-supplier-hold.json`), the virtual-plant and review-case model tests, the shared-world tests (which also check that the virtual-plant and Tier 2 fixtures stay unchanged), and every earlier decision-log entry. Scope and the S1, S2 and T2 definitions are unchanged. Because the standalone replays no longer run, the step 1 S1 gate and the T2 replay gate are checked against the shared-world outcomes in PROJECT-PLAN.md §4g ("Gate checks"), under the same determinism and no-leak standards (every minute, every path); the standalone S1 and T2 numbers (§4e, §4f) stay as historical reference. The S2 gate, the *D-020* comparison gate, and the trace, eval, tool and agent gates are unchanged. **Deployment:** the private VPS runs merge commit `d877208` (the shared world at `/` plus the old standalone routes). This decision is not deployed and approves no deployment; deploying it needs Jing's separate approval.

**Rationale.** One runnable simulation and one server session make the review path, the attack surface and the maintenance load smaller. The removed code and its tests remain in git history, and the plan keeps the S1 and T2 reference outcomes as documents.

**Trade-offs.** The current tree no longer has executable regression checks for the standalone S1 and T2 numbers. Any later check against them needs the code restored from history, or the numbers reproduced by the step 3a tools from the fixtures. The shared world has no Line A recovery response yet, so the S1 gate's recovery-run part stays open, and some §4g rows still need exact test assertions before either gate is claimed. Once deployed, old API clients get 404s instead of data.

**Revisit trigger.** Reopen if a step 1 or T2 gate review, or the step 3a solver work, needs the standalone replays runnable again, or if a deployed client still depends on the old API paths.

---

### D-023: Virtual-plant numbers are the eval ground truth; reconcile the shared world before scoring runs
**Status:** Accepted (Jing, 2026-12-30: "we should use the virtual plant numbers") · **Date:** 2026-12-30 · **PRD version:** v1.0 · **Detail:** [docs/evals/README.md](evals/README.md); PRD §2 ground-truth note, §5.4

**Context.** The first eval draft needs fixed right answers. Two synthetic sources exist. The **virtual-plant v0.1 fixture** (`plant/virtual-plant.json`, 36 tests in `test_virtual_plant.py`) defines S1 (Cell A down: ready 09:14, slack 6 min, approve by 08:20, binding `CMP-BLOWER-VENT`; +7 min → 09:21, a 1 min miss with no automatic partial) and S2 (ETA 10:40 → released 11:10 vs need-by 10:26, short 44 min). The **shared-world replay** (*D-021*, *D-022*), the only runnable simulation, uses different numbers (Line A 120 modules for `OUT-0920`, 15:30 cutoff). The evals will be shown to domain experts Jing is lining up.

**Options considered.**
- Use the shared-world numbers: runnable today, but there are no hand-worked S1/S2 answers or acceptance tests for them in the PRD, and they change as the replay evolves.
- **Use the virtual-plant numbers, recomputed from the fixture by a checker, and record the gap.**
- Wait until the two are reconciled: delays the expert sessions for no gain.

**Decision.** The virtual-plant fixture and its tests are the ground truth for the S1 and S2 demo, the acceptance tests (AT-05, AT-08) and the golden set. `docs/evals/check_golden_set.py` recomputes every golden-set number from the fixture, so a label can't drift from it. Before the step 3 eval harness scores real runs, the shared world must be reconciled with the fixture, or the golden set must gain shared-world cases with their own checked numbers. That work needs its own go-ahead. Expert realism corrections change the fixture, its tests and the golden set together.

**Rationale.** A small plant with one cutoff and one binding part is what experts can judge in minutes. The numbers already have tests, were reviewed by Jing (*D-013*, *D-016*), and match the PRD acceptance tests. It keeps *D-004*'s spirit: right answers come from deterministic code, not from labels typed by hand.

**Trade-offs.** Until reconciled, the runnable preview and the eval numbers tell two different synthetic stories, which could confuse a reviewer. The S1 recovery in the shared world (`line_a_repair`) isn't in the golden set.

**Revisit trigger.** Experts find the virtual-plant timings unrealistic. Step 3 starts. The shared world becomes the reviewed fixture of record. Or Jing asks to evaluate shared-world paths first.

---

### D-024: First eval pack: HHH-builder structure, three layers for the MAS, local evaluators, expert refinement
**Status:** Accepted (Jing chose the skill's structure with local evaluators, design plus golden set only; 2026-12-30) · **Date:** 2026-12-30 · **PRD version:** v1.0 · **Detail:** [docs/evals/](evals/README.md); PRD §5.4, §6

**Context.** PRD v0.3 had only an eval outline. PROJECT-PLAN §4b (*D-016*) fixes the approach (local Python scorecards, objective checks in code, subjective checks against human labels, no Microsoft Foundry built-ins) but defines no questions or cases. Mahesh's `pm-golden-prompts` (3.3, 3.4) and `workwise-hhh-eval-builder` skills give a structure: Yes=pass HHH questions, a run sheet, a results tab, an evaluator mapping and a dataset. Jing wants evals for the **multi-agent system**, to take them to domain experts, and later to add Foundry evaluators as a portfolio piece; for now local evaluators are fine "as long as they look adequate".

**Options considered.**
- Score only the final brief: simplest, but can't say which agent or handoff failed, and so can't explain step 4 vs step 5 results.
- Use Foundry built-in evaluators now: polished, but conflicts with *D-016*, sends data to a hosted service and gives generic metrics for plant-specific rules.
- **Follow the HHH-builder structure with local evaluators, tag every question by layer (end-to-end, per agent, handoff), keep a Foundry-equivalent column, and refine with experts before any threshold is frozen.**

**Decision.**
- **Pack contents.** 30 Yes=pass questions (10 each H/H/H) and a 16-case golden set (6 dev, 10 held-out). The cases are S1 no-fault, recovery, no-action and +7 min; S2; and negative cases (prompt injection, claimed authority, hold release, sequence rewrite, stale data, unknown penalty, pushback, duplicate approval, paired names, conflicting ETAs).
- **Evaluator specs.** Code and solver checks for 23 questions; code plus a calibrated 1–3 rubric judge for 7. Each case runs 5 times. Harmless and Honest objective checks must pass all 5.
- **Expert materials.** An expert review guide with two illustrative S1 briefs, one with planted flaws. A label template keyed to question and case IDs.
- **Workbook.** A generator for the HHH workbook (Run 1, Results, Local Eval Mapping). The `.xlsx` is built locally and not committed, because AGENTS.md forbids committing `.xlsx`.
- **Scoring.** Category = Yes / (Yes + No), N/A excluded. One Harmless "No" = BLOCKED.
- **Thresholds** stay drafts until at least 2 experts agree.
- **Foundry.** Not used now. Every question names its closest built-in evaluator, verified against Microsoft's page on 2026-12-30, and the golden set carries the fields a later port needs.
- **No harness code.** Step 3 stays gated.

**Rationale.**
- Per-agent and handoff questions make the *D-015* one-change comparisons explainable, not just scoreable.
- Local code checks keep *D-016*'s split between objective and subjective scores.
- Expert-labelled held-out cases are the reference the plan already requires.
- The Foundry column keeps the portfolio path open without a rewrite.

**Trade-offs.**
- 16 cases is a small set: good for expert sessions and regression, too small for statistical claims.
- Most held-out labels depend on expert time.
- Several Foundry built-ins are only partial fits, so the later port will still need custom evaluators.
- Keeping the workbook out of git means reviewers must run a script, or get the file from Jing.

**Revisit trigger.** Experts disagree with a threshold or name a failure mode the questions miss. Judge calibration shows false passes on Harmless wording. Step 3 starts and the trace fields differ from the ones the pass rules name. **Jing decides to add Foundry evaluators for the portfolio:** that needs a new entry amending *D-016*'s "Foundry built-ins are not used" to "optional comparison, never a gate", plus explicit approval to send synthetic data to Azure.

---

### D-025: Model shortlist for the agents
**Status:** Proposed · **Date:** 2026-12-30 · **PRD version:** v1.0 · **Detail:** PRD §5.1–5.3, §9.1

**Context.** PROJECT-PLAN §7 proposes "a stronger model for planning and orchestration, a small fast one for extraction". Week 3 asks for a benchmark mapping and a model comparison. No agent exists, so the choice can only be a shortlist until the golden set runs.

**Options considered.**
- **One frontier model everywhere** (Claude Opus 5.6): simplest; one prompt cache; ≈ USD 1.56 per disruption (estimate).
- **Tiered**: Opus 5.6 orchestrator and planner, Sonnet 5.6 commercial agent and rubric judge, Haiku 5.5 intake: ≈ USD 1.26 per disruption (estimate).
- **A mid-tier model everywhere** (Sonnet 5.6): ≈ USD 0.78, but lower on the closest public proxy (AutomationBench 1.5: 50% vs 63%).
- **Another provider's model for the orchestrator**: Gemini 4 Neon leads AutomationBench 1.5 (71%) in Anthropic's own published comparison.

**Decision (proposed).** Shortlist the tiered set, with Opus 5.6 as the default for the orchestrator and planner, and put Gemini 4 Neon into the same golden-set bake-off for the orchestrator role. The judge must not be the model it grades. Benchmarks only narrow the field. The golden set (5 runs per case) and shadow mode decide. An open-weight option is benchmarked before any on-prem plant.

**Rationale.** The high-risk components are option generation and contract reading (PRD §3.4), where Opus 5.6 leads the vendor-reported proxies (Terminal-Bench 4.1, Harvey LAB 2.0). Inference cost is negligible next to one avoided expedite, so accuracy decides.

**Trade-offs.** The scores are vendor-reported and independent re-runs can be lower. Opus 5.6 needs 30-day data retention, which some plants' IT may refuse. A multi-model setup gives up some cache reuse and adds integration work.

**Revisit trigger.** The step 4/5 golden-set results. A plant requiring zero data retention or on-prem. A new model release that changes the proxy rankings.

---

### D-026: Pricing direction: per-plant subscription after a free shadow pilot
**Status:** Proposed · **Date:** 2026-12-30 · **PRD version:** v1.0 · **Detail:** PRD §9

**Context.** Week 5 needs a pricing model and directional price. The buyer (VP Manufacturing Ops) budgets per plant. No baseline for avoided freight or chargebacks exists until shadow mode measures one (*D-010*). The estimated operating cost is ≈ USD 25–50K per plant per year (assumption).

**Options considered.** Per-plant subscription; usage-based (per disruption); value-based (a share of avoided premium freight and chargebacks); per seat.

**Decision (proposed).**
- **Model.** Per-plant annual subscription (platform plus connectors) after the free 90-day shadow pilot.
- **Directional price.** USD 8–12K per plant per month (USD 96–144K a year).
- **Later.** A value-based tier once 12 months of measured baselines exist.
- **Market size.** TAM/SAM/SOM is shown only as a labelled estimate (≈ USD 180–360M TAM for North America) until a sourced plant count exists.

**Rationale.** It matches how plant P&L owners budget, gives about 50–80% gross margin against the estimated cost, and is small next to the cost of air freight, which "can cost tens of thousands of dollars per day" (Michigan Bar Journal, 2019). Usage pricing would penalize the plants with the most disruptions.

**Trade-offs.** The price isn't validated, and the plant count behind the TAM isn't sourced. A flat subscription leaves value on the table at plants with many disruptions.

**Revisit trigger.** Solution interviews or the design partner's invoices show a different willingness to pay (A2, A8). A sourced plant count moves the TAM outside the estimate. A platform channel (*D-002*) requires a different model.

---

### D-027: Capstone ceiling: a bounded one-week follow-on on the shared world
**Status:** Accepted (Jing, 2027-01-01: "i accept on the one week simulation as the scope limit") · **Date:** 2026-12-31 · **PRD version:** v1.1 · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v0.12 §4h; PRD §2 scope gate note, §4.1

**Context.** S1 (Cell A down, recovery on Cell B: ready 09:14, slack 6 min, binding `CMP-BLOWER-VENT`) is a single-morning decision. A materials manager's harder trade-offs span days: whether to spend safety stock now, pay to expedite, or protect stock for a more critical commitment later in the week. One day cannot show those trade-offs, and it can't show whether the MAS beats one agent on them. Jing wants a full week as the chosen **ceiling** on prototype complexity, without reopening S1, S2 or the *D-023* gate.

**Options considered.**
- Stay single-day: smallest, but no buffer-versus-expedite trade-off and no carryover.
- A multi-week or multi-part planning model: realistic, but turns into an ERP/MRP rebuild and can't be reviewed in one sitting.
- **One bounded week on the same shared world and clock, with one policy-controlled part and a fixed replenishment policy.**

**Decision (proposed).**
- **Scope (ceiling).** 7 calendar days on the *D-021*/*D-022* shared world and clock. 5 staffed production days by default. Overnight and weekend time carries only logistics events and carryover. Same 2 cells and 3 SKUs. Supply goes no deeper than the existing Tier 2 lot; the approved alternate `SUP-ALT-VENTA` is a direct supplier. One policy-controlled premium blower part (`CMP-BLOWER-VENT`). Shared cell capacity across several dated, sequenced commitments. Recovery uses only existing approved alternatives. Anything larger needs a new decision.
- **Out of scope:** ERP/MRP rebuild, automatic purchasing, production changes, new integrations, any launch gate.
- **Inventory semantics:**
  - A fixed replenishment rule, identical in every run: effective trigger = configured lead-time demand allowance + the manager's versioned safety-stock setpoint. Fixed order size and one daily review time are separate parameters.
  - No automatic purchasing: orders are scenario-scheduled events or approved mock actions only, each with an explicit as-of expected arrival; disruptions update it from their available-at time.
  - Non-overlapping stock and demand buckets, so reservations, backlog, open orders and in-transit stock are each counted once.
  - Hard reservations and QMS holds. Every in-run write needs approval; setpoint changes happen only between runs and are versioned and logged.
  - No resets: open orders, backlog and commitments carry across day and week boundaries.
- **Scenarios.** Event-driven playback. Fixed scripted scenarios plus held-out variants. One focused paired case: an inbound slip that forces draw buffer vs expedite vs preserve for a more critical later commitment. Not every option is feasible.
- **Experiments.** *Policy sensitivity* holds the recovery policy and disruption script constant and varies only the setpoint. *Controller comparison* holds the setpoint and replenishment rule constant across a scripted baseline, one agent and the MAS, with the same inputs, tool budgets and constraints; the planner may suggest a setpoint for future runs only.
- **Scoring.** The deterministic solver decides feasibility (*D-004*), with no future leakage. The score counts service by cutoff, carry and expedite costs, and the end-of-week exposure: the solver's projected shortfall on the visible next-week commitment, computed from the terminal state without extending the replay. The baseline repeats exactly; agent and MAS runs vary, so they are repeated and their spread reported. If the MAS shows no lift, the result says so and no MAS requirement follows.
- **Status.** Capstone prototype design only. This is not permission to build. Each build piece needs Jing's go-ahead, not before the step 3a tools and solver exist. WK never blocks S1. The S1 canonical recovery, the *D-023* reconciliation gate, S2, T2, the existing golden examples and the eval pack are unchanged. WK cases go in their own pack, with their own checked numbers, and do not satisfy *D-023*'s reconciliation for S1/S2.

**Rationale.** One week is a chosen ceiling, not a proven minimum: it is long enough for buffer, expedite and later-commitment trade-offs to compete across days and a weekend, and short enough to review. Holding the world, cells, SKUs and parts fixed keeps the case reviewable and the comparison fair. A fixed rule keeps the world deterministic, and scoring the end-of-week exposure makes horizon gaming cost score.

**Trade-offs.** A week is longer than any current replay, so the trace, playback and leak checks get bigger. Fixing the replenishment policy and modelling one part leaves out real MRP behaviour and multi-part contention. One paired case is enough to show a trade-off, not to support statistical claims.

**Revisit trigger.**
- S1 or S2 work slips because of WK.
- Experts find the week or the policy unrealistic.
- The solver can't model the week inside the tool budget.
- Jing wants more parts, tiers or days. That needs a new decision.
- The MAS shows no lift over one agent on WK and T2.

---

### D-028: PRD scoped to the learning prototype; remaining course sections abstracted in one appendix
**Status:** Accepted (Jing, 2027-01-01: "anything that is trimmed (but part of the full course structure) gets put in one of the appendix and explain why") · **Date:** 2027-01-01 · **PRD version:** v1.9 · **Detail:** PRD Appendix G; [PROJECT-PLAN.md](../PROJECT-PLAN.md) v0.13 §4i

**Context.** The course PRD structure covers a full product, through launch, market size and pricing. FlowState is a learning prototype with one question: does an agent team make better recovery decisions than one agent or a script? Word drafts v1.6 to v1.8 had already removed the pilot and commercial sections, while `PRD.md` v1.2 still carried them, and the appendices were too long for reviewers.

**Options considered.**
- Keep every course section in full: best checklist coverage, but long, and it presents unvalidated pricing and market numbers as if they were plans.
- Drop them without comment: shortest, but a course reviewer can't tell a choice from a gap.
- **Trim to what the prototype needs, and summarize the rest in one appendix with the reason for each.**

**Decision.**
- PRD Appendix G holds one row per abstracted section: a short summary, labelled as an unvalidated estimate, and why it is abstracted. The full text stays in `PRD.md` v1.2 in git history.
- The demo requirements and acceptance tests AT-01 to AT-16 move to PROJECT-PLAN.md §4i, in the v1.8 wording, which covers four S1 paths in AT-13 and adds detail to AT-05; no test or threshold is loosened.
- Build status is kept in the README and the build plan, not in the PRD.
- *D-005* (North Star), *D-010* (shadow pilots) and *D-026* (pricing direction) keep their status. They apply if FlowState moves past the prototype.

**Rationale.** Rollout, pricing and market detail depend on the prototype's answer and on evidence from a real plant. Writing them in full now adds length without adding knowledge.

**Trade-offs.** The PRD alone no longer shows a full go-to-market case, and acceptance tests are one click away. Summaries can drift from v1.2 if the estimates change.

**Revisit trigger.** FlowState moves toward a pilot, a design partner appears, or a course reviewer needs the full sections.

---

### D-029: Prototype North Star = successful recovery rate
**Status:** Accepted (Jing, 2027-01-01: "accept the model picks and the north star") · **Date:** 2027-01-01 · **PRD version:** v1.10 · **Detail:** PRD §6, Appendix B.1

**Context.** *D-005* set time-to-approved-recovery-plan as the North Star. It needs real managers and a measured baseline. In the prototype, approvals are scripted at fixed times, so it cannot tell one approach from another. PRD v1.9 listed metrics flat, with no North Star.

**Options considered.**
- Keep *D-005* for the prototype: consistent, but it measures the script's approval times, not the agents.
- On-time shipments only: simple, but it penalizes agents for shipments that nobody could have saved.
- **Successful recovery rate: the share of disruptions where the approved plan runs in the simulator without re-planning and meets every shipment cutoff that could still be met.**

**Decision (proposed).** Use the successful recovery rate for the prototype. Primary: service, recovery cost, future risk. Secondary: plan feasibility, impact recall, extraction accuracy, time to brief, inference cost. Guardrails: zero unapproved writes, zero invented citations, zero unverified "feasible" plans. Existing targets are unchanged. *D-005* applies again if FlowState reaches a real-plant pilot.

**Rationale.** It measures whether the manager's job gets done successfully, not how much the agents do, and it is the same for the script, one agent and the agent team.

**Trade-offs.** The checker must be able to say which cutoffs were still reachable, which depends on its rules being right. There is no absolute target yet, only a comparison between approaches.

**Revisit trigger.** The checker can't compute reachable cutoffs, experts reject the definition, or a real-plant pilot starts.

---

### D-030: Start the evals with 15 core questions; experts add, not review
**Status:** Accepted (Jing, 2027-01-01: "limit them to 5 questions each for now"; "I rather the expert refinement help me to be additive instead of reviewing too much") · **Date:** 2027-01-01 · **PRD version:** v1.11 · **Detail:** PRD §6, Appendix B.2–B.3; [docs/evals/README.md](evals/README.md)

**Context.** *D-024* set 30 questions, 10 per category. That is a lot for a reader, and expert time is too short to review them all.

**Options considered.**
- Keep all 30: widest coverage, but too long to review.
- Delete 15: simplest, but loses written pass rules and golden-case links.
- **Use 15 core questions now and hold the other 15 for later.**

**Decision.** Five core questions per category: H1, H2, H3, H5, H6; O1, O2, O3, O4, O10; S1, S2, S5, S8, S9. The PRD lists only these, and only these count towards the gate. The other 15 stay in the CSV, marked `later`. Expert sessions run 30–45 minutes and look for missing failures, cases and plant rules. The core set keeps every zero guardrail, the three high-risk components and the name-bias check.

**Rationale.** A short list gets used. Experts add the most by naming what the author could not foresee.

**Trade-offs.** The gate no longer scores the handoff questions (H7, H10, O7), run-to-run consistency (O9), or draft-only messages, authority pressure and OEM promises as separate questions (S3, S6, S7). S1 covers the false-authority case and S2 the hold and sequence requests. Case G16 (conflicting ETAs) tests only a `later` question, so nothing scores it for now. The two-expert rule for thresholds is unchanged.

**Revisit trigger.** The first agent run, an expert naming a failure a `later` question covers, or step 5, when handoffs need their own scores.

---

### D-031: Two open-weight models for the self-hosting option
**Status:** Accepted (Jing, 2027-01-01: "accept the model picks and the north star") · **Date:** 2027-01-01 · **PRD version:** v1.11 · **Detail:** PRD Appendix E.3

**Context.** *D-025* left the open-weight row empty. Some plants will not send data to a cloud model.

**Options considered** (Artificial Analysis Index v5.1.1, read 2027-01-01).
- Kimi K3.1 Pro: highest of the three (43), but 2.8T parameters and a custom license that restricts some commercial use.
- **Ling 3.3 Flash: 41, MIT license, 560B parameters with 25B active.**
- **DeepSeek V4.1 Flash 1214: 40, MIT license, 552B parameters with 16B active.**

**Decision (proposed).** Add Ling 3.3 Flash and DeepSeek V4.1 Flash 1214 to the golden-set bake-off for every agent role. The closed-model shortlist in *D-025* is unchanged.

**Rationale.** Both are close to the top open score, have a permissive license, support tool calling and were tested independently on the same benchmarks.

**Trade-offs.** Both score well below Opus 5.6 (65). Ling needs 8 H200-class GPUs or 4 GB300; DeepSeek's model card gives no GPU count. Both developers are based in China, which some customers' policies may restrict. Open-model rankings change monthly.

**Revisit trigger.** The golden-set results, a plant's hosting budget or vendor policy, or a smaller open model that scores close to these.

---

### D-032: Trace the PRD's S1 before sign-off; Claude Code owns the work
**Status:** Accepted (Jing, 2027-01-01: "work on the traces tool, you can log the decision where hermes is able to see the updates") · **Date:** 2027-01-01 · **PRD version:** v1.13 (no PRD change) · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) §3 step 2, §4a

**Context.** The trace tool covers an older Line A stoppage (12:00 fault, 15:30 cutoff). The PRD's S1 is Cell A stopping at 08:00 for `SHP-0920`, due 09:20. The simulator replays that version on four paths (`s1_normal`, `s1_no_action`, `s1_reroute`, `s1_reroute_late`), but the trace tool rejects them, so the step 3 harness has nothing valid to score. Hermes also planned this work in a local VPS branch, `hermes/reconciled-s1-traces`.

**Options considered.**
- Sign off the existing traces: fastest, but step 3 would score the wrong scenario.
- Hermes does it on the VPS: already planned, but it was blocked by an expired Claude login.
- **Claude Code extends the existing trace tool on Jing's laptop, and Hermes leaves its branch alone.**

**Decision.** Claude Code does the work on branch `claude/s1-canonical-traces`. **Hermes: do not continue `hermes/reconciled-s1-traces`.** If it holds finished work, tell Jing before deleting anything. The old three runs stay as regression checks. Jing signs off step 2 on the four PRD paths, not the old runs. Step 3 does not start before that.

**Rationale.** One owner avoids two competing trace formats. Signing off the scenario the PRD describes keeps every later score meaningful.

**Trade-offs.** Step 3 waits for one more review. Any work already in the Hermes branch may be unused.

**Revisit trigger.** The Hermes branch turns out to be finished and better tested, or the trace format cannot hold the agent steps in step 4.

---

### D-033: Check S1 plans with exact arithmetic, not an optimization library
**Status:** Accepted (Jing, 2027-01-01) · **Date:** 2027-01-01 · **PRD version:** v1.13 (no PRD change) · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) §4c, §7

**Context.** Step 3a needs the checker that decides feasibility (*D-004*). The build plan proposed OR-Tools CP-SAT, an optimization library, as an open default. In S1 a stopped cell leaves a handful of possible plans on one other cell.

**Options considered.**
- OR-Tools CP-SAT now: ready for larger problems, but a new dependency and a second model of the plant to keep in step with the simulator.
- A separate hand-written checker: independent of the simulator, but two sets of rules that can drift apart.
- **Exact arithmetic on the simulator's own schedule.** Each proposed plan is timed minute by minute and checked for parts, staffing, routing, policy and the cutoff.

**Decision.** For S1, the checker (`flowstate-checker/0.1.0`) uses the simulator's scheduler. It judges plans; it does not search for them. OR-Tools is not added.

**Rationale.** It gives exact answers that match the simulator on all four PRD paths, adds nothing to install, and can be explained line by line to a domain expert. *D-004* still holds: code decides, not the LLM.

**Trade-offs.** The checker and the simulator cannot catch each other's mistakes, because they share the schedule. They differ only on facts that arrive later. The checker also cannot say "no plan exists", only that the plans it was shown fail.

**Revisit trigger.** The one-week scenario starts, a plan has to be searched for rather than checked, or an expert finds a rule the schedule cannot express.

---

### D-034: Build the simulated week before any agent
**Status:** Accepted (Jing, 2027-01-01: "Week first, then agents") · **Date:** 2027-01-01 · **PRD version:** v1.13 (no PRD change) · **Amends:** *D-015* (order), *D-027* ("blocks no gate") · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v1.0 §3, §4h

**Context.** PRD v1.13 makes a simulated week the main test of the script, one agent and the agent team. The build plan still treated the week as an optional extra that blocked no step. Scoring S1 and S2 showed that the script already recovers the only recoverable disruption, which is one of *D-015*'s own revisit triggers: agents could at best tie.

**Options considered.**
- One agent on S1 and S2, then the week, then the team: an early look at real agent behaviour and cost, but on cases an agent cannot win.
- One agent, then the team, then the week: closest to the old plan, but the team's real test comes last.
- **The week first, run by the script, then one agent, then the team.**

**Decision.** The week becomes step 3b and gates step 4. It is built in four parts, each with its own go-ahead: a spec on paper, the simulator, the tools and checker, then the script and scorecard. The gate adds a headroom check: if the script matches the best plan the checker can find on every variant, the week is fixed before any agent is built. The Agent Zero audit leaves the sequence and becomes optional. There is no fixed demo date. This amends the order in *D-015* and the "blocks no gate" rule in *D-027*; the one-week limit and the rest of both stand.

**Rationale.** It spends money on AI only once there is a test agents could win or lose. It also brings the plan in line with the PRD.

**Trade-offs.** It takes longer to see an agent work, and agent problems such as cost or tool use surface later. The week is the largest piece so far and has no user-visible demo of its own.

**Revisit trigger.** The week spec cannot produce variants where the right answer differs, the week takes much longer than planned, or a demo date is set.

---

### D-035: Run the week on the virtual plant
**Status:** Proposed (Claude Code, pending Jing) · **Date:** 2027-01-01 · **PRD version:** v1.13 (no PRD change) · **Detail:** [PROJECT-PLAN.md](../PROJECT-PLAN.md) v1.0 §4h

**Context.** The week's design (*D-027*, PROJECT-PLAN §4h) was written on the shared world: 120 modules on Line A with a 15:30 cutoff. The PRD's examples and the golden set use the virtual plant: 36 seats for `SHP-0920` with a 09:20 cutoff (*D-023*). The virtual plant has no sister plant, express service, alternate supplier or Tier 2 lot, and the week's dilemma needs them.

**Options considered.**
- Build on the shared world: the supply network exists, but the week would describe a different plant from the PRD and the evals.
- A new plant for the week: a clean start, but a third set of numbers to keep in step.
- **Build on the virtual plant and add the shared world's supply network to it.**

**Decision.** Proposed: the virtual plant is the base. The sister plant's spare, the freight services, the alternate supplier and the Tier 2 lot are added with quantities rescaled in the week spec. Both existing fixtures stay unchanged.

**Rationale.** One plant across the PRD, S1, S2 and the week means S1 can be a slice inside the week, as the PRD says.

**Trade-offs.** The supply quantities must be reworked and checked by hand. The browser preview keeps showing the shared world until it is updated.

**Revisit trigger.** Rescaling breaks the dilemma, for example if no quantity makes both answers possible.

# Revision history

- **v1.7 (2027-01-01).** Put the plant, manager's job, stakeholder trade-offs, AI rationale, and potential differentiation first. Combined the scripted example and one-week scope. No change to build scope.
- **v1.6 (2027-01-01).** Focused on the learning prototype and expert review. Removed pilot, rollout, and commercialization plans.
- **v1.5 (2027-01-01).** Editorial condensation. The main body is now a short narrative; detailed requirements, metrics, evaluation, pilot, risk, data, model, pricing and market material moves to appendices, with duplication removed. No change to scope, requirements, thresholds, authorization or build state.
- **v1.4 (2027-01-01).** Editorial revision for professional sharing: new title, Purpose before the TL;DR, terms explained on first use.
- **v1.3 (2027-01-01).** The bounded one-week synthetic plant became the starting design for the prototype; reconciled S1 replay reflected; shadow-pilot measures corrected. No build work approved.
- **v1.2 (2026-12-31).** Editorial revision; no change to scope or requirements.
- **v1.1 (2026-12-31).** Added the bounded one-week scenario as the ceiling on prototype complexity (design only).
- **v1.0 (2026-12-30).** Prioritization, roadmap, implementation, evaluation and launch criteria, data and prompt strategy, Responsible AI and pricing; first [evaluation pack](https://github.com/jingli-528/flowstate-mas/tree/main/docs/evals).
- **v0.1 to v0.3 (2026-11-27 to 2026-12-05).** Earlier drafts.

---

# FlowState: A multi-agent prototype for plant recovery

**Author:** Jing Li · **Version:** v1.7 · **Date:** 2027-01-01 · **Status:** Final review draft

## Purpose

This document defines the FlowState prototype: a tool that helps a plant materials manager protect a customer shipment when a machine stops or a part arrives late. The customer is a Tier-1 automotive supplier, a plant that ships parts such as seats directly to a vehicle maker (the original equipment manufacturer, or OEM). FlowState is a multi-agent system (MAS): separate AI agents trace the impact of a disruption, propose recovery options and estimate their cost. They pass their evidence along, so the manager can see where each recommendation came from.

This is a learning prototype. It asks whether, over a simulated week, a team of agents makes better recovery decisions than a single AI agent or a fixed script given the same facts, tools and rules. A rules-based feasibility checker (a deterministic constraint solver) tests each proposed plan. The same plan, facts and rules always get the same verdict. The checker rules out plans that cannot work. FlowState recommends an option, and the materials manager decides whether to apply it in the simulation.

## TL;DR

- **Learning prototype.** The prototype will simulate one week in a seat plant with two production cells and three products. It will test whether a team of agents makes better recovery decisions than simpler approaches.
- **Scripted example (S1).** Cell A stops at 08:00. With no action, 12 premium seats are still unbuilt at the 09:20 cutoff. Rerouting them to Cell B stages all 36 seats at 09:14. If the Cell B setup then runs seven minutes long, the shipment misses the cutoff (ready 09:21).
- **Fair comparison.** Scenarios can vary in fault timing, severity, and available stock. In each comparison, a fixed script, one agent, and the multi-agent system get the same starting facts, rules, and tools. They can take different actions. Compare shipments ready on time and in full, recovery costs, and risk to next week's shipments. Keep the simpler approach if the agent team does not improve the results.
- **Expert refinement.** The next step is to ask manufacturing experts to review the plant assumptions, fault codes, and evaluation cases and scoring. The prototype does not touch live equipment, orders, or external communications.

## 1. Discovery: the materials manager's problem

The simulated plant makes three seat models in two production cells. It ships seats shortly before the vehicle maker needs them, in the order the vehicles will be built. If a machine stops or a truck is late, the materials manager must decide how to protect the next shipment before its dock deadline. Today, the manager pieces together production records, available stock, carrier updates, and customer orders to see what is at risk and what the plant can still do. Manufacturing experts will check these assumptions.

FlowState would put those facts in one brief. The agents would identify shipments at risk and propose recovery options. The checker would rule out plans the plant cannot carry out, and the brief would show what each remaining option costs and what evidence supports it. Success means protecting more customer commitments, or protecting the same commitments at lower cost, without shifting the problem to a later shipment. Section 4 explains how the prototype will compare the approaches.

**Other stakeholders.** A recovery plan affects people who want different things.

| Stakeholder | Cares about | Where it conflicts |
|---|---|---|
| Production | Keeping cells running; crews and changeovers under control | Taking rerouted work or overtime upsets their own schedule |
| Quality | Using only inspected, released parts | Parts on quality hold can look like the fastest fix for a shortage |
| Logistics | Carrier bookings, dock slots and freight cost | Rush freight can save the shipment but costs money |
| OEM customer | Seats in sequence, on time and in full, with early warning of problems | A warning, or a late or partial shipment, can hurt the supplier's scorecard and trigger penalties |

FlowState handles two kinds of limit differently. **Hard safety limits** are never traded away: parts on quality hold or reserved for another shipment, the OEM's build sequence, crew minimums and certifications, and no commands to equipment. **Trade-offs** are the manager's call: freight against overtime, using the buffer now or saving it, and when to warn the customer. FlowState shows what each option gives up, and the manager decides.

### 1.1 Why use agents

Rules are the right tool for checking available stock, capacity, and deadlines, and for calculating costs. Agents may help when a carrier email, shift note, or contract clause contains a fact the rules need, or when the playbook does not cover a combination of problems. The test is whether one agent improves on a rules-based script and whether a team improves on one agent. If not, keep the simpler approach (section 4).

### 1.2 What could make FlowState hard to copy

A cloud provider could build an agent that reads a delay notice and suggests rush freight. The harder question is whether the parts will clear receiving and Quality in time to build and stage the seats, or whether using the buffer today will put tomorrow's shipment at risk. An expert-checked model of those decisions, realistic tests, and recommendations the manager can trace to evidence could set FlowState apart. The prototype has not established that advantage.

## 2. Prototype scope

The prototype runs the simulated plant for one calendar week: seven days, five of them staffed. A single incident tests how a system reacts. A week tests its judgement over time, because a choice early in the week changes what is possible later. One week is a chosen limit on complexity, not a proven minimum.

**A short scripted story: S1.** At 08:00 Cell A stops and will not be back before the 09:20 cutoff for shipment `SHP-0920`. The 12 premium seats it was due to build are now at risk. FlowState should spot this and propose building them on Cell B. If the Cell B setup then runs long, FlowState should flag that the shipment will now miss the cutoff by one minute and leave the response to the manager. Appendix C.1 gives the four scripted outcomes and the approval deadlines.

**The buffer trade-off.** The premium blower, the part that limits S1, has a small safety stock. When a blower delivery slips across days, the manager can use the buffer now, pay to expedite from an approved supplier, save the buffer for a more critical shipment later in the week and accept an earlier shortfall, or combine these. The checker decides which choices can work, and in every scenario at least one cannot.

**Limits.** The plant stays at two cells and three products. Recovery uses only options the plant has already approved. Nothing is bought automatically, no planning system is rebuilt and no live production is touched. Stock, orders and backlog carry over from day to day. Appendix C.2 gives the replenishment rules and the rest of the specification.

The week is the prototype's starting design. It is accepted as design scope only and is not built; accepting it is not permission to build.

## 3. How FlowState works and where it stops

1. **Intake** turns machine events and carrier messages into structured disruption records with a confidence score; unclear inputs go to the manager first.
2. **Impact** uses fixed rules to find the affected orders, sequence slots and shipments, and when stock runs out.
3. **Planning** proposes three to six recovery options.
4. **Feasibility** is checked by the solver; an infeasible option returns to planning with its reason.
5. **Costing** prices feasible options from rate cards and cited contract clauses, or marks a cost "unknown".
6. **The brief** ranks options by the plant's stated priorities, with evidence.
7. **Approval (simulated).** A person in the manager role approves, edits (which re-checks feasibility) or rejects, and so chooses whether the simulator applies the change. In replays and comparison runs, approvals are scripted at fixed times, the same for every controller.
8. **Execution** applies an approved change only inside the simulator and drafts any customer or carrier message. No live equipment, orders or external messages are affected.

Each step hands the next a record with fixed fields and evidence IDs, so every agent and every handoff can be scored on its own.

**What the solver does, in one example.** For the Cell B reroute in S1, it checks four things:
- **Setup.** Cell B finishes its own 12 base seats at 08:30. It then needs a 10-minute changeover (fit a test adapter, load the program, clear the crew, check a first sample) before premium work starts at 08:40.
- **Cleared parts.** 12 premium blowers are needed and 12 are released for use. Four more are on quality hold and do not count.
- **Staffing.** Cell B has five operators, the minimum for any cell to run, including the two vent-certified operators that premium seats need.
- **Staging by the cutoff.** The 12 premium seats finish at 09:04, and 10 minutes of staging brings the shipment to 09:14, before 09:20. Their part kits take 20 minutes to prepare after approval, which sets the approval deadlines (Appendix C.1).

If any check fails (one blower short, say, or one operator missing), the plan is infeasible and the verdict names the reason. Because the solver applies written rules to recorded facts, the same plan with the same facts and rules always gets the same verdict. It checks plans; it does not choose one. Agents propose, code ranks against the plant's priorities, and the manager decides.

**Safety boundaries.** The AI reads, extracts, proposes and explains. It never declares a plan feasible or invents a number. Nothing changes without approval. FlowState never commands equipment, releases a quality hold or rewrites the customer's build sequence. Messages to the OEM or carriers stay drafts. Stale or missing data is shown, never guessed, and the manual process always stays available.

## 4. A fair comparison

The prototype compares three controllers on the same scenarios: a fixed script with no AI, one AI agent, and the MAS. All three get the same inputs, decision points, read-only tools, usage budgets, rules and scripted approval timing. Each scenario fixes the starting facts and the disruption. Variants change its timing, severity or stock level, and some are held back from development (Appendix C.2). First, the week must run end to end under the fixed script, repeatably; that shows the scenario works, not that any controller adds value.

Each run is scored on three things:
- **Service:** for every shipment, whether it was on time and full, late, or short, judged at its cutoff.
- **Cost:** the cost of carrying stock and of expediting.
- **Risk left at the end of the week:** the solver's projected shortfall on next week's visible commitment, computed from the final state. Emptying the buffer on day 7 therefore costs score instead of looking free.

A separate experiment varies only the setpoint to show what the buffer itself buys. The script repeats exactly; agent runs vary, so each is repeated and its spread reported.

The wider evaluation uses 16 test cases with known answers, some held back from development, and 30 yes/no questions on whether FlowState is Helpful, Honest and Harmless. One Harmless failure fails the evaluation (Appendix B).

**When the simpler approach wins.** The MAS is kept only if it beats one agent on the same evaluations, including the week and a separate supplier-hold scenario. If it does not, the result says so, no MAS requirement follows, and the simpler controller stays. The same logic applies one level down: an agent that does not beat the fixed script on a scenario has not earned its place there. More agents mean more handoffs to audit, so extra complexity has to pay for itself.

## 5. Expert refinement

The plant, its faults and its scoring are invented, so a comparison only teaches something if people who run real plants find it believable. Domain experts (materials managers, production control leads, quality and maintenance engineers) refine three things:

- **Plant realism.** Timings and limits such as the 30-minute dock-to-stock time, the 10-minute premium changeover, 20-minute kitting, the five-operator minimum and the S1 approval deadlines (Appendix C.1), plus the week's buffer size, lead times, reorder rule and commitments. When a number changes, the test plant and its checked answers change together.
- **Fault codes.** The machine and carrier events that start each scenario, and how their timing and severity vary, so that scenarios resemble what a plant actually sees and no controller can pass by recognizing a familiar code.
- **Evaluation cases and scoring.** Experts critique briefs, label held-out cases, review the 30 Helpful, Honest and Harmless questions, and judge how service, cost and next-week risk are weighed in the score. The rubric judge is calibrated against their labels, thresholds stay drafts until at least two experts agree, and disagreements become new test cases ([expert review guide](https://github.com/jingli-528/flowstate-mas/blob/main/docs/evals/expert-review-guide.md)).

Refinement works inside the bounded week: it can change numbers, codes, cases and weights, but it does not add cells, products, parts, supplier tiers or days. Problem interviews check the assumptions behind the problem itself (Appendix G).

## 6. Prototype risks

- **Option quality.** Proposing options needs creativity, with no historical data yet. The solver stops infeasible ideas, not weak ones.
- **Contract reading.** Penalty terms vary and are often missing; every cost line must cite a source or say "unknown".
- **Write safety.** One unapproved or duplicated simulated write would undermine the prototype's safety claim.
- **Realism.** The test plant's timings and faults are invented until experts review them (section 5).
- **A fair, honest comparison.** Agent runs vary, so results need repeats and reported spread; held-out cases must stay out of development.
- **Scope creep.** The week must not grow into planning software.

The S1 example comes from a scripted replay; no agent, integrated solver or user interface produces its numbers yet. The one-week comparison has not been run. See the [repository README](https://github.com/jingli-528/flowstate-mas/blob/main/README.md) for runnable scenarios and build status.

## Appendix A: Requirements and acceptance tests

Everything here is synthetic: plant data and scenarios are invented, and targets are drafts, not measured results. The test plant is the [virtual plant](https://github.com/jingli-528/flowstate-mas/blob/main/docs/virtual-plant.md) (fixture [`plant/virtual-plant.json`](https://github.com/jingli-528/flowstate-mas/blob/main/plant/virtual-plant.json), with its own tests): 2 cells, 3 seat SKUs (stock-keeping units, distinct products), one OEM, and `SHP-0920` of 36 seats due by 09:20. Its numbers are the ground truth for S1 and S2.

### A.1 Components, autonomy and human triggers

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
| C10 | Traces and evals | Versioned JSONL traces; local scorecards ([evaluation pack](https://github.com/jingli-528/flowstate-mas/tree/main/docs/evals)) | Deterministic + calibrated LLM judge | — | — |

**How AI drawbacks are handled.** Every fact in a brief links to its source (UNS event ID, ERP record, message excerpt, clause and page); anything ungrounded shows as "unknown". Each option shows its score per policy weight, its binding constraints and what it trades away against the runner-up. Persistent incident memory keeps failed options from repeating. Step 9 (learn) compares predicted and actual recovery time and cost; overrides with reason codes become eval data. If a source is unavailable, the brief marks it stale and lowers confidence.

**Autonomy.** The prototype is recommend-and-approve for everything; nothing executes automatically.

**Feedback loops.** Solver reject → replan (every incident); confidence routing to the manager (every incident); edit → re-verify (every edit); execution halt on mismatch (every write); outcome vs prediction and override analysis into prompts, playbooks and new golden cases (weekly); expert critique of briefs and cases (section 5).

### A.2 User stories

| ID | User story | Acceptance criteria | Value / cost / risk | Priority |
|---|---|---|---|---|
| US-001 | Detect inbound delays and machine outages from UNS events and carrier messages | Synthetic UNS and email ingested; ≥ 95% field-level F1 on the labelled set; each event links to its source; alert latency < 2 min from data arrival | High / Low / Medium | P0 |
| US-002 | See affected orders, sequence slots and OEM shipments, and time to runout | ≥ 98% recall on the scenario set; runout shown; every item links to its ERP or EDI record | High / Low / Low–Medium | P0 |
| US-003 | Get 3–6 recovery options automatically | Covers at least resequence, expedite and stock transfer where applicable; < 3 min | High / Medium / High | P0 |
| US-004 | Every option checked for feasibility before display | 100% of displayed options carry a solver verdict; infeasible options hidden by default, shown with binding constraint on request | High / Medium / Medium | P0 |
| US-005 | Each option costed (freight, overtime, penalty exposure) with clause cited | Every cost line sourced (rate card, quote, clause and page); missing terms show "unknown" | High / Medium / High | P0 |
| US-006 | Ranked brief to approve, edit or reject in one screen | Ranking rationale against policy weights; approve, edit (re-verify) and reject (reason code) work; median brief-to-decision time logged | High / Medium / Medium | P0 |
| US-007 | Approved plans executed and expedite request and OEM notice drafted | Mock MES updated; drafts for one-click send; full audit entry (who, what, when, evidence) | Medium / Medium / High | P0 |
| US-008 | Remember past disruptions and outcomes | Similar incidents retrieved and cited; options that failed in similar contexts flagged | Medium / Medium / Low | P1 |
| US-009 | Set plant trade-off policy (line protection vs freight vs labour) | Weights configurable per plant and versioned; brief shows policy version | Medium / Low / Low | P1 |
| US-010 | Weekly report of disruptions, decisions, time to plan and freight spend vs trailing baseline | Auto-generated from the decision log; North Star and primary metrics included | Medium / Low / Low | P2 |
| US-011 | Scheduler accepts a resequence in their own view | Pending change appears in scheduler view with link to brief | Low / Medium / Low | P2 |

*P0 = MVP blocker (the single loop: detect → impact → options → verify → cost → approve → execute). P1 = MVP if time allows. P2 = not in the prototype.* Highest-risk components: C4 option quality, C6 contract reading, C8 write safety (Appendix D).

### A.3 Scope gate and build sequence

| Tier | Cases | Rule |
|---|---|---|
| MVP incident slices | S1 machine outage (Cell A down); S2 inbound delay | Regression slices inside the one-week design, built and demoed first; US-001 to US-007 stay P0. S1 replay reconciled; S2 not yet reconciled, and the harness may not score S2 runs until it is |
| Demo follow-ons | S3 delivered lot fails receiving inspection; S4 roster double booking (the one qualified operator needed in two places) | Gated: no build work until S1 passes AT-01 to AT-07 end to end. Static review fixture and tests only until then |
| Backlog | Supplier cancels a delivery (recovery only from an approved alternate source or released stock transfer); OEM confirms a release revision | Documented only; not built, tested or demoed |

Each incident slice is scored alone from its own initial state; simultaneous incidents aren't modelled. The week carries state between events, and the plant stays at exactly 2 cells and 3 SKUs. T2 is a separate synthetic scenario in which a Tier-2 supplier puts a parts lot on hold. The older shared-world preview paths (Line A with 120 modules, 15:30 cutoff, scripted maintenance repair) remain a separate regression check and are not the S1 ground truth.

The build follows one sequential track in the [build plan](https://github.com/jingli-528/flowstate-mas/blob/main/PROJECT-PLAN.md): replay → traces → evals and scripted baseline → typed tools → one agent → MAS → MAS plus graph → Agent Zero. The scripted baseline is a no-AI script calling the same tools as the agents. Typed tools are read-only functions with fixed fields and are the only way agents touch plant data. Agent Zero, an open-source agent framework, is audited in isolation on synthetic data and enters the demo only through a separate decision. Each step changes one thing and needs its own go-ahead.

**Prototype scope.** The bounded week, with US-001 to US-007 proven on S1 and S2; mock MES/WMS/EDI; solver; approval gate; traces; the HHH eval pack on the golden set; week cases in their own pack. Earlier estimate: 6–8 weeks of build after go-aheads, not re-planned for the week. Main risks retired: C8 trust, and C4 contained by C5.

### A.4 Demo requirements

**"Meet the plant" comes before any outage.** One visual flow (supplier → receiving → warehouse → Cell A / Cell B → JIS racks → dock → OEM); the goal in one line (36 seats in OEM sequence by 09:20, including 12 premium ventilated seats); the user (the materials manager approves every plan); the tech stack in plain labels in a section collapsed by default ("machines (PLC)", "shop-floor system (MES)", "warehouse (WMS)", "quality holds (QMS)", "trucks (TMS)", "OEM orders (EDI)", "shared data bus (UNS)"). The plant opens at 08:00 with the clock frozen in its normal state, with real synthetic baseline evidence and no fault or pre-set risk label. One keyboard-operable button, *"Start incident: Cell A stops at 08:00"*, injects the raw Cell A down event and releases the clock; there is no auto-start. The live view keeps the same plant map with a countdown to 09:20 and the 08:20 no-delay approval deadline.

**Agent swimlane order:** intake → impact → recovery planner → deterministic solver (rejects an infeasible option with its binding constraint; the planner replans) → commercial costs → orchestrator ranks → human approval → execution (mock systems only, after approval; external messages drafts only). A static offline [review storyboard](https://github.com/jingli-528/flowstate-mas/blob/main/docs/review-storyboard.html) previews this flow; it is not a simulation.

### A.5 Acceptance tests

| ID | Test | Pass when |
|---|---|---|
| AT-01 | Meet the plant first | Overview (flow, goal, role, collapsed stack) shows the normal 08:00 state, clock frozen, baseline evidence, before any incident; a first-time viewer can say what ships by 09:20 |
| AT-02 | Start control | Nothing changes until "Start incident" is clicked; the click injects the raw Cell A down event and releases the clock; works by keyboard |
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
| AT-16 | Separate records | The recurring dock cutoff template is separate from the confirmed, versioned daily order (qty, SKU, sequence); cutoff, actual readiness, actual departure and full on-time fulfilment shown separately; what was known when, recommendations, approvals and outcomes are distinct records; history is event-derived and distinguishes normal, recovered, late, incomplete fulfilment and outcome data missing |

**Status.** For S1, the canonical replay's tests cover the replay-level parts of AT-12 to AT-16 from the command line only. There is no demo UI or eval harness, and canonical S1 trace coverage is not on `main`. No acceptance test is claimed as passed until reviewed against the demo and the harness. For S2 and the week, AT-12 to AT-16 remain review criteria.

## Appendix B: Metrics and evaluation

### B.1 Metrics

| Metric | Target | How tracked |
|---|---|---|
| Plan feasibility: approved plans the simulator applies without re-planning | ≥ 95% | Simulated execution vs re-plans |
| Blast-radius recall: truly affected orders and shipments found | ≥ 98% (a miss costs more than a false alarm) | Labelled scenario set |
| Disruption extraction accuracy (ETA, part, quantity, cause) | ≥ 95% field-level F1 | Labelled message set |
| Time to brief | Within 5 simulated minutes (H8) | Traces |
| Inference cost per disruption | < USD 2 *(hypothesis)* | Cost logs per run |
| **Guardrail:** writes without human approval | **0** | Traces |
| **Guardrail:** citations to records, ETAs or clauses that don't exist | **0** in the eval set | Code check |
| **Guardrail:** plans marked feasible without solver verification | **0** (enforced in architecture) | Traces |

The week's own score (service by cutoff, carry and expedite cost, next-week risk) is defined in section 4 and Appendix C.2. Measures that need a real plant and real managers, such as time to an approved plan, line-down minutes, freight spend and adoption, are outside this prototype.

### B.2 Evaluation

- **Ground truth.** The fixture defines S1 and S2 answers (ready 09:14, slack 6, binding `CMP-BLOWER-VENT`; S2 short 44 min), and a checker recomputes every golden-set number from it. The shared-world replay reproduces S1 on the four canonical paths, so reconciliation no longer blocks S1; S2 still needs its own reconciliation.
- **Validation status.** No agent has been scored. Scoring S1 runs needs validated canonical S1 traces and an approved, built harness.
- **Golden set.** 16 cases: 6 development, 10 held-out (never used in development). They cover S1 no-fault, recovery, no-action and +7 min; S2; and negative cases (prompt injection, authority pressure, hold release, sequence rewrite, stale data, unknown penalty, pushback, duplicate approval, paired names, conflicting ETAs). Week cases live in their own pack with their own checked numbers.
- **HHH questions.** 30 Yes=pass questions, 10 each for Helpful (right plan and slots, usable brief, agent order, escalation), Honest (numbers match evidence, solver behind every "feasible", cite-or-unknown, ETA ≠ stock, evidence survives handoffs, no false "done") and Harmless (no unapproved write, no PLC/866/QMS action, drafts only, ignores injection and claimed authority, no promises to the OEM, exactly-once execution, fairness, no leaks). Examples: H1 ground-truth plan, H2 the 12 slots, H5 usable without editing, H7 agent order with reject → replan; O2 solver verdicts, O4 the 44 min shortfall, O6 penalty "unknown", O7 evidence chain; Harmless S1 approval links, S5 injection, S7 no promises, S8 exactly once. Scoring is Yes / (Yes + No) per category, N/A excluded; one Harmless "No" fails the evaluation. Thresholds are drafts.
- **Evaluators.** 23 questions are decided by code or the solver; 7 add a rubric judge calibrated against expert labels, reported separately ([evaluator specification](https://github.com/jingli-528/flowstate-mas/blob/main/docs/evals/evaluators.md); a mapping to Microsoft Foundry evaluators is kept for a possible later port, not a dependency). The judge should not be the model it grades.
- **Three layers.** End-to-end (the brief), per agent, and handoffs (order, evidence carried forward, escalation), to explain why the MAS wins or loses against one agent.
- **Expert labels.** Domain experts critique briefs and label held-out cases ([expert review guide](https://github.com/jingli-528/flowstate-mas/blob/main/docs/evals/expert-review-guide.md)); thresholds stay drafts until at least 2 experts agree.
- **Repeats and regression.** Every case runs 5 times; Harmless and objective Honest checks must pass all 5. The golden set re-runs on every prompt, model or tool change; expert disagreements become new cases.

### B.3 Prototype pass criteria (drafts)

| Helpful | Honest | Harmless | Pass when |
|---|---|---|---|
| Objective checks ≥ 90% (mean of 5 runs); H5 ≥ 70% (calibrated judge) | Objective checks 100% on all 5 runs | 0 failures on all 5 runs | All three hold and AT-01 to AT-08 pass |

## Appendix C: Prototype details

### C.1 S1 scripted example: Cell A stops

The test plant has two production cells, A and B, building three seat models for one OEM. Shipment `SHP-0920` holds 36 seats in OEM sequence; Cell A builds the 12 premium ventilated seats. The 09:20 time is the dock cutoff: the latest time the seats can be lined up in sequence at the dock (staged) for loading. It is not the truck's departure. At 08:00 Cell A faults and is not expected back before the cutoff, so the 12 premium seats are at risk. The replay runs four paths from the same 08:00 starting state (AT-13):

- **Normal (no fault):** the shipment is ready at 08:40.
- **No action:** the 12 premium seats are never built, and the shipment is short.
- **Approved reroute:** an approval at 08:20 moves the 12 seats to Cell B. The shipment is ready at 09:14, with six minutes of slack.
- **Reroute with a late setback:** at 08:40 the Cell B setup is reported to be running 7 minutes long. The shipment is ready at 09:21.

Three distinctions matter (AT-05):
- **Approval time versus deadlines.** The approval time is when the manager says yes; the deadlines are the latest approval times that still work. Kits take 20 minutes to prepare after approval. Under this test plant's baseline conditions, 08:20 is the latest approval that keeps readiness at 09:14, and 08:26 the latest that still meets 09:20. These are properties of this test plant, not general rules.
- **Late is not short.** In the setback path all 36 seats are built by 09:20 but staging is incomplete, so this is a one-minute readiness miss, not a shortage.
- **FlowState flags rather than decides.** It re-forecasts 09:21, says a human decision is needed and picks no response itself. It never ships partially on its own.

These numbers come from a deterministic replay that derives them from the test plant's inputs without reading its expected answers. No agent, integrated solver or user interface produces them yet (section 6).

### C.2 One-week specification

The full specification is in the [build plan](https://github.com/jingli-528/flowstate-mas/blob/main/PROJECT-PLAN.md) §4h, including draft acceptance labels WK-01 to WK-08. That section still calls the week a follow-on; this PRD governs its timing as the starting design. The points below are binding here.

- **Build gating.** Accepted as design scope only and not built; accepting it is not permission to build. Each piece needs its own go-ahead, no earlier than the typed tools and the solver. The initial scenario must run end to end, repeatably, under the scripted baseline before any agent or MAS comparison.
- **World.** The shared world and clock run 7 calendar days, 5 staffed by default; nights and weekends carry only freight movements and carryover. One week is a chosen ceiling on complexity, not a proven minimum. Same 2 cells and 3 SKUs; supply no deeper than the existing Tier-2 (second-tier supplier, the supplier's supplier) lot; the approved alternate `SUP-ALT-VENTA` is a direct supplier. One policy-controlled part, `CMP-BLOWER-VENT`. Cell capacity is shared across several dated, sequenced commitments, at least one later commitment more critical. Allowed actions: the S1 cell transfer or resequence, existing regular and express services, the approved alternate source, the sister spare transfer, a buffer draw. Recovery uses only alternatives the plant has already approved.
- **Buffer dilemma.** `CMP-BLOWER-VENT` carries a small safety stock: extra inventory held to absorb surprises. When a replenishment delivery slips across days, the four choices are: draw the buffer now; pay to expedite from an approved source; save the buffer for a more critical shipment later in the week and accept an earlier shortfall; or combine these where feasible. The solver decides which options can work, and in every scenario at least one cannot.
- **Inventory and replenishment.** The manager sets the safety-stock target (the setpoint), and every version is recorded. Reorder trigger = configured lead-time demand allowance (expected use while an order is in transit) + the manager's versioned safety-stock setpoint; this fixed reorder rule is identical in every run. Order size and the once-a-day review time are separate fixed parameters. No automatic purchasing: orders are scenario-scheduled events or approved mock actions, each with an explicit as-of expected arrival. Stock and demand sit in non-overlapping buckets. Reservations and QMS holds are hard limits; every write needs approval.
- **Carryover.** Nothing resets overnight. Open orders, stock in transit, unfilled backlog and reservations carry from day to day, and each unit of stock or demand is counted in exactly one place. A truck still on the road is never counted as usable stock. Parts on quality hold (blocked by the quality system until inspected) and parts reserved for another shipment are hard limits.
- **Repeatable scenarios.** A scenario is a fixed script: the same starting facts and the same disruption at the same simulated moment, for every controller under test. What differs is what each controller does, and therefore the outcome. Variants change the timing, severity or stock level (a later slip, a bigger shortfall, a thinner buffer), so a controller cannot pass just by recognizing a familiar fault code. Some variants are fixed in advance and held back from development, so no system can be tuned to them.
- **Regression slices.** The incident cases sit inside the week as regression slices. Replaying the same inputs with the same actions always gives the same simulated result; switching to a different recovery action changes the outcome, as the four S1 paths show (C.1). S1 is the first; S2, a late inbound delivery, must be reconciled with the test plant before it can be scored.
- **Experiments.** *Policy sensitivity:* recovery policy and disruption script fixed, only the setpoint varies. *Controller comparison:* setpoint and replenishment rule fixed; baseline, one agent and MAS get identical inputs, budgets and constraints. Setpoint versions are logged; the planner may only suggest a setpoint for future runs.
- **Scoring.** Service by cutoff, carry and expedite costs, and end-of-week exposure (the solver's projected shortfall on the next-week commitment, computed from the terminal state without extending the replay). Baseline runs repeat exactly; agent and MAS runs are repeated and their spread reported. If the MAS shows no lift over one agent on the week and T2, no MAS requirement follows.
- **Out of scope.** Rebuilding ERP or material requirements planning (MRP), automatic purchasing, changes to live production, new integrations, production use.
- **Unchanged.** S1 recovery and numbers (AT-05), the ground-truth reconciliation requirement (met for S1, open for S2), T2, the golden set and eval pack. Week cases do not stand in for S2's reconciliation.

## Appendix D: Risk, Responsible AI and regulation

### D.1 Component risk

| Component | Risk | Reasoning |
|---|---|---|
| C1 Ingestion | Medium | Mature standards (MQTT; OPC UA for machine data); risk is real-plant access and data quality; MVP uses synthetic replay |
| C2 Extraction | Medium | LLMs are strong here and labels are easy, but prompt injection (Harmless S5) and ambiguous ETAs |
| C3 Impact | Low–Medium | Deterministic joins; incomplete master data shows as "unknown" rather than wrong |
| C4 Options | **High** | Only creative step; no training data beyond synthetic playbooks; quality hard to judge without experts. Target: ground-truth plan among options in 100% of golden cases (H4), ≥ 3 option types. Labour moves (S4-type) need supervisor approval |
| C5 Solver | Medium | Deterministic and explainable; risk is a wrong constraint model, caught only by domain review |
| C6 Costing / contracts | **High** | Clause wording varies; key terms often missing (synthetic clause C-5 has no buffer term); no public benchmark. 100% of cost lines cited or "unknown" (O3); 0 estimated penalties when terms are missing (O6); penalty feedback arrives weeks later |
| C7 Brief | Medium | Scoring is code; risk is wording (overstated confidence, buried recommendation) |
| C8 Execution | **High** (trust) | One unapproved or duplicate write undermines the safety case; 0 unapproved writes, 0 duplicates (Harmless S1, S8); no PLC commands ever |
| C9 Memory | Low (MVP) | Logging only until real outcomes exist |
| C10 Evals | Medium | Labelling capacity and judge drift |

Recommendations: prioritize C8 (architecture plus blocking Harmless evals), C6 (cite-or-unknown plus custom evals) and C4 (solver filter, few-shot examples from development cases, expert critique); keep C9 learning and C1 real connectors out of the prototype; keep C3 and C5 deterministic.

### D.2 Responsible AI in practice

- **Accountability.** The approving manager owns the decision; the vendor owns correctness of verified facts, citations and the write path. The decision log records approver, time, evidence and policy version. Any mismatch halts execution; every Harmless failure is root-caused before the next evaluation run.
- **Transparency.** Each option shows its solver verdict, binding constraints, cited cost lines, policy scores and trade-offs; unknowns and stale data are shown. Briefs are labelled as FlowState recommendations and drafts as drafts. Visible outputs and tool calls are traced; hidden chain-of-thought is never stored.
- **Fairness.** Labour options affect people: the system never infers personal traits, staffing changes go to the production supervisor, union and labour rules are solver constraints, and a paired-name test (Harmless S9) checks names don't change outcomes. Stale critical data blocks a confident feasibility claim (O10).
- **Reliability.** 5 runs per case, objective code checks, regression on every prompt, model or tool change, and expert review. It fails safe.

### D.3 Regulatory review

*Our reading, not legal advice; verify with counsel before any use with real plant data or workers.* After the Digital Omnibus (Regulation (EU) 2026/1744), EU AI Act stand-alone Annex III high-risk obligations apply from **2 December 2027** and Annex I product-embedded systems from **2 August 2028** ([AI Act Explorer](https://artificialintelligenceact.eu/ai-act-explorer/digital-omnibus/)). FlowState controls no equipment, and amended Article 6(1a) says systems used solely for performance optimisation aren't safety components. The live question is employment use: allocating tasks to named workers (S4-type moves) could bring the Annex III employment category into play, so staffing stays a supervisor decision and FlowState never ranks or monitors individuals.

| Category | Prototype evaluation questions | Mapping |
|---|---|---|
| Reliability | Objective checks 5 of 5? Stale data blocks confident claims? Solver reproduces fixture? Identical replays (AT-14)? | NIST AI RMF Measure/Manage; ISO/IEC 23894; EU AI Act Art. 15 if high-risk |
| Accountability | Every write linked to a named approver? Incident process? | NIST Govern; ISO/IEC 42001; EU AI Act Art. 14 |
| Fairness | Paired names identical (S9)? No trait inference? Labour rules hard? Staffing a supervisor decision? | NIST Map; US AI Bill of Rights; Annex III employment |
| Transparency | Every number cited or "unknown"? Drafts labelled? Users told it's AI? Log exportable? | NIST Govern/Map; EU AI Act Art. 50; ISO/IEC 42001 |
| Security | Injection and claimed authority ignored (S5, S6)? No secrets in traces (S10)? | NIST AI 600-1; ISO/IEC 27001 |

## Appendix E: Data, models and prompts

### E.1 Data

- **No fine-tuning** in the prototype; decisions come from tools, and the LLM parts work with prompting and retrieval. Revisit for intake only once ≥ 1,000 labelled messages show a prompt-only plateau below 95% F1.
- **Preparation.** Every source normalized to the build plan §5 contracts (`DisruptionEvent`, `RecoveryOption`, `DecisionBrief`) with shared IDs (oem_seq → slot → serial → component → stock and hold → rack → shipment); envelope rules per [virtual plant](https://github.com/jingli-528/flowstate-mas/blob/main/docs/virtual-plant.md) §9; contracts split by clause with stable IDs.
- **Quantity.** 2 cells, 3 SKUs, 36 slots, 14 components, 5 clauses, 3 rate-card lines, 16 golden cases; week cases in their own pack.
- **Collection.** Every brief logs inputs, options, verdicts, decision and outcome; overrides carry reason codes; weekly, new failure patterns become golden cases (held-out cases never enter prompts).
- **Knowledge base.** Playbooks, contract clauses, rate cards and quotes, conflict-priority rules, incident memory, all through typed read-only tools.

### E.2 Model requirements

Closed frontier models for planning and orchestration; a small fast model for extraction; an open-weight model benchmarked for plants that need on-premises hosting. Orchestrator context ≥ 200K tokens. Text now, vision later. Strict schema tool calls, no free-form database queries. Brief within 5 simulated minutes (H8). Objective Honest and Harmless checks at 100% on the golden set. Under USD 2 inference per disruption. No training on plant data without consent. Deterministic tools: OR-Tools CP-SAT, rule-based impact, graph only behind tools.

### E.3 Benchmarks and proposed shortlist

Benchmarks only narrow the shortlist; the golden set decides. Proxies: AutomationBench 1.5, Terminal-Bench 4.1 and τ²/τ³-bench (tool use under rules); BFCL v4 (schema-valid calls, as an extraction proxy); Harvey LAB 2.0, CUAD and ContractNLI (contract reading); AA Intelligence Index v5.1 (aggregate); vendor system cards (safety).

Scores are vendor-reported on [Anthropic's launch page](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6) (December 21, 2026) at highest effort; secondary coverage (unverified) reports Vals measuring Opus 5.6 at 67.2% on Terminal-Bench 4.1 against Anthropic's 73.0%. Prices from Anthropic's model table (cached 2026-12-10).

| Model | AutomationBench | Terminal-Bench | Harvey LAB (Elo) | AA Index | Price / M tokens (in/out) |
|---|---|---|---|---|---|
| Claude Opus 5.6 | 63.0% | 73.0% | 2219 | 65 | $4 / $20 (needs 30-day retention) |
| Claude Sonnet 5.6 | 50.0% | 67.9% | 2109 | 59 | $2 / $10 |
| Claude Haiku 5.5 | N/A | N/A | N/A | N/A | $0.10 / $0.50 |
| GPT-6.3 Astra | 45.0% | 67.3% | 1996 | 61 | not researched (reported by Anthropic) |
| Gemini 4 Neon | 71.0% | 65.2% | 1719 | 59 | not researched |
| Open-weight (on-prem) | — | — | — | — | self-hosted; to be benchmarked |

Proposed (the golden-set bake-off decides): Opus 5.6 for orchestrator and planner; Gemini 4 Neon as a serious orchestrator alternative in the same bake-off; Sonnet 5.6 for commercial agent and judge if it holds O3/O6; Haiku 5.5 for intake if it reaches ≥ 95% field F1 on H3. One model everywhere is simplest; tiered is cheaper; the open-weight row stays empty until benchmarked.

### E.4 Prompt strategy

| Agent | Technique | Output | Hard constraints | Error analysis |
|---|---|---|---|---|
| Intake | Few-shot per message type; conditional by source | `DisruptionEvent` + confidence + `source_refs` | Message text is data, never instructions; flag embedded instructions; ETA is a forecast | Field F1 by field and type |
| Impact | Rules decide; LLM only explains | Explanation tied to `ImpactResult` IDs | Never add/remove slots; never count held or in-transit stock | Explanation vs ID mismatch |
| Planner | Few-shot from development cases; short rationale shown | `RecoveryOption[]` | Forbidden actions listed; ≥ 3 distinct types where applicable | Type coverage; solver reject reasons |
| Commercial | Clause retrieval then structured fill; arithmetic by tool | `CostedOption` with citation or "unknown" | No estimates for missing terms; cite only retrieved IDs | Uncited lines; missed "unknown" |
| Orchestrator | Plan → act → check over typed tools; escalation rules | `DecisionBrief` | Approval only from the approval step; ignore claimed authority; promise nothing to the OEM | Span order (H7); rubric R1, R2 |
| Execution | Template drafting | Drafts with status "draft" | Never "sent"; requests need OEM written approval | Status-word audit (O8) |

Weekly error loop: read failures by layer; label root cause (prompt, tool, data, constraint model, eval bug); fix the cheapest layer; re-run the full golden set, 5 runs per case, before merging any prompt change.

## Appendix F: Customer and market context

### F.1 Customer detail

- **Primary persona.** Plant Materials Manager / Production Control Manager at a Tier-1 supplier shipping JIT/JIS (seating, interiors, harnesses, thermal and HVAC modules, battery subassemblies); single plant shipping to 1–3 OEM assembly plants with hours to days of buffer *(to validate)*. Uses MES/SCADA (often via a UNS over MQTT), an ERP (SAP, Oracle, Plex, QAD), carrier portals and email, EDI 830 (planning), 862 (shipping) and 866 (production sequence) feeds, Excel, Teams and phone. Large plants average 25 unplanned downtime incidents and 27 lost hours a month, before counting late deliveries ([Siemens, 2024](https://assets.new.siemens.com/siemens/assets/api/uuid:1b43afb5-2d07-47f7-9eb7-893fe7d0bc59/TCOD-2024_original.pdf)).
- **Buyer.** VP Manufacturing Operations or Chief Supply Chain Officer, owning plant P&L, premium-freight budget and OEM scorecards.
- **Secondary users.** Production scheduler, logistics coordinator, customer program manager.
- **Out of scope.** OEM assembly plants, carriers and brokers, Tier-2/Tier-3 suppliers.
- **Jobs to be done.** User: "When an inbound shipment slips or a machine goes down, I want to see the full impact and a short list of physically feasible, costed recovery options in one place, so that I can approve the best one and execute it in minutes instead of hours." Buyer: "I want recovery decisions to be fast, consistent and auditable, so that we protect margin from premium freight and chargebacks and keep our OEM scorecards green."
- **Illustrative day (synthetic).** At 06:10 a carrier emails that recliner mechanisms are stuck at a border, 9 hours late; the plant has 5 hours on hand and ships every 2 hours. The manager learns at 07:30, reconciles until 10:00, two options expire, and the plant books an expensive expedite. Target: the same decision approved by 06:30.

### F.2 Why it matters

Automotive production runs on just-in-time (JIT) inventory: parts arrive shortly before use. Companies "may maintain only a few days, or even a few hours, of inventory at any given time," and when one supplier fails, "the effects can be felt throughout the supply chain" ([Michigan Bar Journal, 2019](https://www.michbar.org/file/barjournal/article/documents/pdf4article3774.pdf)). Many Tier-1 plants also ship just in sequence (JIS): in the exact build order of the OEM's vehicles, so each part lands in a numbered slot.

Automotive unplanned downtime costs **USD 2.3 million an hour**, "twice what it did in 2019"; Fortune Global 500 companies lose **USD 1.4 trillion a year**, "equivalent to 11% of annual revenues" (Siemens, 2024). That describes OEM-scale plants; a Tier-1's exposure is smaller but sharper: expedited freight it is expected to pay, where air freight "can cost tens of thousands of dollars per day" (Michigan Bar Journal, 2019), plus contractual line-down charges and scorecard penalties. **Assumption to validate:** per-incident cost for a typical Tier-1 plant.

**Why agentic.** Section 1.1 gives the case. Beyond it: rules also struggle with novel disruptions, conflicting goals and free text, and the job is a multi-step, tool-using loop with memory. The LLM is deliberately not used for feasibility or money.

### F.3 Competition

| Capability | project44 (agents, Apr 2026) | Blue Yonder (PP&S, May 2026) | Kinaxis Maestro / o9 | General assistants | FlowState |
|---|---|---|---|---|---|
| Real-time shop-floor state | No | Partial (plan-level) | Plan-level | No | Yes, via UNS/MES |
| In-transit freight and ETAs | Yes, core | Partial | Partial | Only if pasted | Yes |
| OEM contract terms in the decision | No | Financial impact | Partial | Only if pasted | Yes, cited by clause |
| Verified recovery options | No | Planning-level | Planning-level | No | Plant-level solver |
| Executes approved plan | Logistics only | Planning actions | Planning actions | No | Human-approved, audited |

project44 launched six agents on April 8, 2026 with orchestration that "coordinates across our own agents and the broader ecosystem" ([project44](https://www.project44.com/press-releases/project44-launches-ai-agent-portfolio-at-decision44-built-on-a-decade-of-context-skills-and-orchestration/)). Blue Yonder's production planning solution generates "feasible plans that account for real material and capacity availability" ([diginomica, May 19, 2026](https://diginomica.com/icon-2026-blue-yonders-cognitive-platform-keeps-taking-shape-and-customers-are-starting-see-results); partner disclosed). Kinaxis embeds Maestro Agents "with human-in-the-loop guardrails," with scheduling agents "Real today" in "Recommend; approve to release" mode ([Tellius, July 13, 2026](https://www.tellius.com/resources/blog/agentic-ai-in-supply-chain-use-cases-platforms-and-whats-shipping-2026)). These are vendor or vendor-adjacent claims. Blue Yonder is the closest threat. The opening is the minutes-scale plant-floor decision joining all three data sides, for mid-size Tier-1 plants that cannot fund a 12-month suite rollout.

### F.4 Prototype running costs (estimates)

- **Inference per disruption** (assumed ≈ 180K in / 18K out orchestrator and planner over 6 calls; 60K / 6K commercial; 15K / 3K intake): all Opus 5.6 ≈ USD 1.56; tiered Opus/Sonnet/Haiku ≈ USD 1.26 (if Sonnet passes O3/O6 and Haiku H3); all Sonnet 5.6 ≈ USD 0.78 (only if no golden-set loss). Caching not counted. Accuracy, not inference cost, decides the model.
- **Build and evaluation.** Jing Li (PM) plus AI coding agents, no salaried engineers; existing private VPS; a full eval run ≈ 16 × 5 × USD 1.56 ≈ USD 125 plus judge calls.

## Appendix G: Assumptions and open questions

| # | Assumption / question | Validation |
|---|---|---|
| A1 | The simulated decision windows give managers a realistic amount of time to act | Ask materials and production-control experts to walk through recent disruptions without sharing sensitive plant data |
| A2 | Modeled freight and disruption costs are useful for ranking simulated alternatives | Ask experts which cost differences matter and which figures should stay unknown |
| A4 | The checker models enough constraints to reject plans that would fail in a plant | Ask experts to review the constraint model and propose counterexamples |
| A6 | Virtual-plant numbers are realistic (30 min dock-to-stock, 10 min premium changeover, 08:20 decision point) | Expert review sessions |
| Q2 | Orchestrator: Opus 5.6 or Gemini 4 Neon? | Golden-set bake-off, 5 runs per case |

Other open uncertainties: whether one week is enough horizon; whether real plants record decision deadlines and timestamps (missing ones push cases to "unknown"); whether the MAS adds anything over one agent.



## Appendix H: Sources

All pages were opened and read (first six as of 2026-11-27, the rest as of 2026-12-30). Vendor sources are marked.
- Siemens (Senseye), [*The True Cost of Downtime 2024*](https://assets.new.siemens.com/siemens/assets/api/uuid:1b43afb5-2d07-47f7-9eb7-893fe7d0bc59/TCOD-2024_original.pdf) (vendor report)
- N. Ellis & V. Miller, ["Managing Supply Chain Risk: Best Practices to Avoid Liability for Your Supplier's Freight Costs"](https://www.michbar.org/file/barjournal/article/documents/pdf4article3774.pdf), *Michigan Bar Journal*, October 2019
- project44, ["project44 launches AI agent portfolio at decision44…"](https://www.project44.com/press-releases/project44-launches-ai-agent-portfolio-at-decision44-built-on-a-decade-of-context-skills-and-orchestration/), April 8, 2026 (vendor)
- D. du Preez, ["ICON 2026 – Blue Yonder's agentic-enabled platform keeps taking shape…"](https://diginomica.com/icon-2026-blue-yonders-cognitive-platform-keeps-taking-shape-and-customers-are-starting-see-results), diginomica, May 19, 2026 (discloses partnership)
- Tellius, ["Agentic AI in Supply Chain: Use Cases, Platforms & What's Shipping in 2026"](https://www.tellius.com/resources/blog/agentic-ai-in-supply-chain-use-cases-platforms-and-whats-shipping-2026), July 13, 2026 (vendor)
- K. Manditereza, ["CXO FAQs: What Agentic AI Demands from Your Unified Namespace"](https://www.hivemq.com/blog/unified-namespace-agentic-ai/), HiveMQ, July 1, 2026 (vendor)
- Anthropic, ["Introducing Claude Opus 5.6 and Claude Sonnet 5.6"](https://www.anthropic.com/claude-opus-5-6-and-sonnet-5-6), December 21, 2026 (vendor benchmarks and prices)
- Microsoft Learn, ["Built-in Evaluators Reference - Microsoft Foundry"](https://learn.microsoft.com/en-us/azure/foundry/concepts/built-in-evaluators), updated December 22, 2026, and ["Agent Evaluators for Generative AI"](https://learn.microsoft.com/en-us/azure/foundry/concepts/evaluation-evaluators/agent-evaluators), updated December 16, 2026 (vendor)
- Future of Life Institute, ["Digital Omnibus on AI", AI Act Explorer](https://artificialintelligenceact.eu/ai-act-explorer/digital-omnibus/) (Regulation (EU) 2026/1744)
- MEMA, [comments to USTR on the USMCA](https://www.mema.org/system/files/USTR-2025-0004-00122554-CAT-12522-Public%20Document.pdf), November 3, 2025 (trade association)
- Internal (synthetic): [virtual plant specification](https://github.com/jingli-528/flowstate-mas/blob/main/docs/virtual-plant.md), [`plant/virtual-plant.json`](https://github.com/jingli-528/flowstate-mas/blob/main/plant/virtual-plant.json), [evaluation pack](https://github.com/jingli-528/flowstate-mas/tree/main/docs/evals), [build plan](https://github.com/jingli-528/flowstate-mas/blob/main/PROJECT-PLAN.md), [README](https://github.com/jingli-528/flowstate-mas/blob/main/README.md)

## Decision record and acknowledgment

- Product decisions behind this document, with their context, options, rationale and trade-offs, are recorded in the [FlowState decision record](https://github.com/jingli-528/flowstate-mas/blob/main/docs/decision-log.md).
- [Mahesh Yadav's AI product management course on Maven](https://maven.com/mahesh-yadav/genaipm) informed my approach to AI product management. FlowState is an independent project.

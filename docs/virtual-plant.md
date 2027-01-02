# Virtual plant v0.1 (review slice)

**Status:** *D-013* (Accepted, Jing, 2026-12-12). Jing reviewed and approved this slice and the storyboard. **Phase 2 is authorized for the Line A simulation only (*D-016*);** other simulator, mock-service and agent work still needs its own go-ahead.
**Files:** fixture [`plant/virtual-plant.json`](../plant/virtual-plant.json) (`VP-PA-REVIEW-0.1`) · checks [`plant/tests/test_virtual_plant.py`](../plant/tests/test_virtual_plant.py) · architecture map [`virtual-plant.html`](virtual-plant.html) (offline, open in a browser).
**Follow-on review cases (*D-014*, Accepted):** S3 and S4 fixture [`plant/review-cases.json`](../plant/review-cases.json) · checks [`plant/tests/test_review_cases.py`](../plant/tests/test_review_cases.py) · static demo storyboard [`review-storyboard.html`](review-storyboard.html). These are gated behind S1 (section 7c) and change nothing in S1 or S2.
**Replay design (*D-015*, Accepted):** section 6a sets out the normal 08:00 initial state, the "Start incident" control and the replay rules. Jing's go-ahead covers the Line A simulation only (*D-016*, section 11).

Everything here is fictional: plant, enterprise, OEM, supplier, part numbers, prices and contract terms. It is a **static 08:00 snapshot** on one nominal day (plant local time). No clock, simulator, broker, API, agent or live integration exists or is implied. The JSON is the source of truth; if this page and the JSON disagree, the JSON wins and this page is wrong.

## 1. Why this slice

FlowState's MVP needs one believable plant before any agent is built (*D-003*; PROJECT-PLAN step 0). Seat modules are a typical just-in-sequence (JIS) Tier-1 product; a public seating supplier's annual report is the industry context [1]. No figure from [1] is used in the fixture.

This slice is the **first reviewed subset** of the original plant-data target (called "A1" in PROJECT-PLAN v0.2 and in the fixture), not a replacement. That target, kept as a later eval-set extension needing its own review, is about 30 part numbers, 2 lines, 2 OEMs, a 2-day sequence, 20+ seeded variants and about 40 messages.

| Scope item | Fixture value |
|---|---|
| Plant | `PLT-PA` Port Alder seating plant, Lakeshore Seating Systems (fictional), shift 06:00–14:30 |
| Product | LH (driver) front seat module, 1 module per OEM sequence slot |
| Assembly cells | 2 parallel cells, `CELL-A` and `CELL-B`, both qualified for all 3 SKUs |
| Released SKUs | 3: `SKU-LH-BASE`, `SKU-LH-HEAT`, `SKU-LH-PREM` |
| OEM | 1: `OEM-NRM` Northridge Motors, 36 JPH, takt 100 s, 40 min transit |
| Dock | 1 lane `DL-1` (6 racks), 1 trailer `TRL-SEQ-1` (6 racks) |
| Racks | Type `RT-LH6`, 6 positions; pool `RK-101`…`RK-108`; fill zone holds 8 |

## 2. Products, BOM and process

| SKU | Content | Illustrative price |
|---|---|---|
| `SKU-LH-BASE` | Power track, textile trim | USD 640 |
| `SKU-LH-HEAT` | Power track, leather, cushion + back heat | USD 735 |
| `SKU-LH-PREM` | Perforated leather, heat, cushion ventilation | USD 910 |

Every SKU uses 1× each of `CMP-FRAME-LH`, `CMP-TRACK-PWR`, `CMP-SAB-LH`. Variant-critical parts:

| SKU | Foam | Trim | Heater mat | Blower | Harness |
|---|---|---|---|---|---|
| BASE | `FOAM-STD` | `TRIM-TEX` | – | – | `HARN-BASE` |
| HEAT | `FOAM-STD` | `TRIM-LTH` | `HEATMAT-STD` | – | `HARN-HEAT` |
| PREM | `FOAM-VENT` | `TRIM-PERF` | `HEATMAT-PERF` | `BLOWER-VENT` | `HARN-PREM` |

(`CMP-` prefix omitted.) Process OP10–OP100: kit sequencing (MES/WMS) → load and scan kit vs sequence → assemble → **OP40 torque** (OT, nutrunner) → trim → **OP60 end-of-line test** (OT→MES) → serialize and genealogy (MES) → **OP80 quality release** (MES/QMS) → rack scan (WMS) → load and ASN 856 on dispatch (WMS/TMS/EDI).

**Cells.** Both have 5 operators and a 120 s effective cycle (30 modules/h each). `FX-EOL-A` tests the vent blower natively; `FX-EOL-B` does not, so Cell B's premium routing `RT-B-PREM` needs adapter `FX-VENT-ADP-B`. Premium needs 2 vent-certified operators; Cell A has 5, Cell B has 2. Changeovers are 6 min, except Cell B to PREM = **10 min** (adapter 3 + program/routing 1 + crew clearance 2 + first-off on golden sample `GS-PREM-02` 4). The golden sample means no production module is consumed.

## 3. Original OEM sequence, unchanged

Shipment `SHP-0920`: slots 1–36 = OEM sequence `NRM-48301`…`NRM-48336` (866), cutoff **09:20** (862), OEM arrival 10:00. The SKU pattern repeats HEAT, BASE, PREM. Slot *n* goes to rack `RK-10⌈n/6⌉`, position `((n−1) mod 6)+1`, loaded `RK-101`…`RK-106` in order.

| Status at 08:00 | SKU | Slots | Count |
|---|---|---|---|
| `QUALITY_RELEASED` (serial `PA-LH-0920-001`…`012`) | HEAT | 1, 4, 7 … 34 | 12 |
| `SCHEDULED_CELL_B` | BASE | 2, 5, 8 … 35 | 12 |
| `BLOCKED_CELL_A` (proposed to Cell B) | PREM | 3, 6, 9 … 36 | 12 |

FlowState **never rewrites the 866**: slots, racks and positions stay as the OEM sent them (contract clause C-1, conflict rule 5). Every rack holds 2 premium positions, so **no rack is complete without premium**.

## 4. Material balance

Rule: `on_hand = quarantine + reserved + available`. QMS-held stock is quarantine only, never also reserved. "Reserved" = kits already released for `SHP-1020` base and heated modules. Stock already issued to Cell A (2 WIP + 10 staged kits) is outside `on_hand`.

| Component | On hand | Quarantine (hold) | Reserved | Available | S1 need (12 PREM) | Margin |
|---|---|---|---|---|---|---|
| `FRAME-LH` | 60 | 0 | 24 | 36 | 12 | 24 |
| `TRACK-PWR` | 60 | 0 | 24 | 36 | 12 | 24 |
| `SAB-LH` | 48 | 2 (`HLD-SAB-0412`) | 24 | 22 | 12 | 10 |
| `FOAM-STD` | 40 | 0 | 24 | 16 | – | – |
| `FOAM-VENT` | 20 | 0 | 0 | 20 | 12 | 8 |
| `TRIM-TEX` | 30 | 0 | 12 | 18 | – | – |
| `TRIM-LTH` | 30 | 0 | 12 | 18 | – | – |
| `TRIM-PERF` | 18 | 0 | 0 | 18 | 12 | 6 |
| `HEATMAT-STD` | 30 | 0 | 12 | 18 | – | – |
| `HEATMAT-PERF` | 20 | 0 | 0 | 20 | 12 | 8 |
| **`BLOWER-VENT`** | **16** | **4 (`HLD-BLW-2311`)** | **0** | **12** | **12** | **0 (binding)** |
| `HARN-BASE` | 30 | 0 | 12 | 18 | – | – |
| `HARN-HEAT` | 30 | 0 | 12 | 18 | – | – |
| `HARN-PREM` | 18 | 2 (`HLD-HRN-0907`) | 0 | 16 | 12 | 4 |

`HLD-BLW-2311`: supplier lot L-2311, connector crimp suspect, disposition open. Cell A WIP is **not counted and not transferred**: `WIP-A-01` (slot 3, interrupted at OP40) and `WIP-A-02` (slot 6, at OP30) are on QMS hold `HLD-A-0800`; `KITS-A-PREM` (slots 9…36, 10 kits) stays at Cell A pending a human decision.

## 5. Controlled quality release

A module counts toward a shipment only after OP80: all OP40 torque/angle and OP60 EOL results OK, serial bound to slot and component lots, and no open QMS hold. A QMS hold overrides any WMS or ERP quantity (conflict rule 2). FlowState never releases a hold; the 4 held blowers stay held in every case below. Cell B's premium first-off is signed off by the quality technician on the golden sample.

## 6. Worked incident S1: Cell A down (`S1-MACHINE-DOWN`)

**Trigger 08:00.** OP40 nutrunner `AST-NR-A` controller fault; `PLC-A` reports `DOWN`; CMMS `WO-7781` estimates 10:15 (estimate, not confirmed). Cell A is **not** assumed back before the cutoff.

| Time | Cell B block | Check |
|---|---|---|
| 08:00–08:06 | Changeover HEAT→BASE | 6 min |
| 08:06–08:30 | Base run, 12 modules | 12 × 120 s = 24 min |
| 08:20 | **Approval deadline**: blower reservation + 12 premium kits released | kitting 20 min, ends 08:40, off Cell B's critical path |
| 08:30–08:40 | Changeover BASE→PREM (adapter, crew, first-off) | 10 min |
| 08:40–09:04 | Premium run, 12 modules | 24 min |
| 09:04–09:14 | Staging: rack scan, move to `DL-1`, trailer scan | 10 min |
| **09:14** | Ready | **slack 6 min** to 09:20 cutoff; arrival 10:00 |

12 released + 12 base + 12 premium = 36 slots. The proposed allocation (12 each of the 8 premium BOM components for slots 3…36) is **proposed only**; a WMS reservation is a later human-approved write.

**Not assumed:** no 866 rewrite; no transfer or reuse of Cell A WIP or kits; no QMS release of held blowers; no Cell A restart before 09:20; no automatic partial shipment.

**Sensitivity.** +7 min setup or quality delay → ready 09:21, **misses the cutoff by 1 min**. With 0 complete racks without premium, there is no automatic partial. FlowState shows the miss and the binding constraint; a human chooses among: ask the OEM for a short departure hold (C-2, C-3); hot-shot van `RC-HOT-VAN` USD 425 if the OEM accepts split delivery; OEM-approved partial with premium positions empty (C-3). FlowState neither chooses nor executes.

**Note on the fixture statuses.** The `BLOCKED_CELL_A` status and the S1 timeline above are the **worked answer**: the expected output that a replay must reproduce. They aren't inputs. In a replay, the 08:00 initial state has those 12 slots scheduled on Cell A with no risk label (section 6a).

**Follow-on.** Cell B alone makes 30/h vs OEM demand 36/h, and S1 uses all 12 released blowers, so `SHP-1020` premium is at risk unless Cell A recovers or blowers are released. Out of scope here.

**Illustrative money** (synthetic, arithmetic only, says nothing about willingness to pay): `SHP-0920` value USD 27,420 (premium USD 10,920); changeover labor 7 people × 10 min × USD 52/h = USD 60.67; line-disruption clause C-5 USD 300/min after the OEM buffer.

## 6a. Replay design for S1 (*D-015*, Accepted)

This is a design only. The fixture, tests and S1 numbers above don't change. Building it needs Jing's explicit simulator go-ahead.

**Initial state: normal, at 08:00, clock frozen.** Both cells are running. The 12 heated modules are released, base is scheduled on Cell B, and premium is scheduled on Cell A. The confirmed order for `SHP-0920` is shown, and the history panel shows real synthetic baseline evidence. There is no fault, no incident record and no risk label anywhere.

**Start incident.** The presenter clicks **"Start incident: Cell A stops at 08:00"**. That injects the raw OT event (`PLC-A` `DOWN`, `AST-NR-A` controller fault) at 08:00 and releases the clock. Later scripted events, such as CMMS `WO-7781` and its 10:15 estimate, follow at fixed offsets. Nothing is injected before the click.

**Shipment impact is derived, not labelled.** Deterministic rules join the raw event with the authoritative records: Cell A `DOWN` (OT) → the slots MES has routed to Cell A → the confirmed EDI order → racks and `SHP-0920` (WMS). The result is 12 premium slots (3, 6 … 36), every rack incomplete. No AI is used for this step, and no record carries a pre-set "at risk" flag.

**Three runs, one initial state.**

| Run | What happens | Acceptance target (not yet validated) |
|---|---|---|
| No-fault | No incident injected; the eval harness starts the clock programmatically (or through a separate eval control). It does not rely on leaving the demo on its frozen 08:00 screen | 36 slots ready by the 09:20 cutoff, full on-time fulfilment, no incident record |
| Recovery | Click; the S1 plan is approved by 08:20 | Ready 09:14, slack 6 min (section 6) |
| No-action | Click; no plan approved | 12 premium slots not ready at 09:20; shown as a miss, with no automatic partial shipment |

These are the targets a built replay must meet; no replay exists yet, so none of them is a validated result.

**Time rules.** Event times are fixed offsets in the scenario script, never chosen at runtime. Events apply in order of (simulated time, `seq`), where `seq` is a stable, script-assigned sequence number that breaks ties between events at the same simulated time. The clock never passes an event it hasn't applied. A view, agent or brief deciding as of time *t* reads only records whose event time is ≤ *t* **and** that were available (ingested) by *t*; a record stamped earlier but ingested later stays invisible until its ingest time (no future leakage).

**Orders, cutoffs and history are separate records.**
- **Dock cutoff template:** a recurring slot (`DL-1`, 09:20 daily). 09:20 is the dock readiness and loading cutoff, not the actual departure time, which is recorded separately as an outcome. The template says when, not what.
- **Confirmed daily order:** the versioned 862/866 for the day (qty 36, SKU mix, sequence `NRM-48301`…`48336`). A new version never overwrites an old one.
- **History:** prior days are derived from synthetic events, not hand-labelled. Each day is classed as normal, recovered, late (missed the cutoff), incomplete fulfilment (shipped short of the confirmed order) or outcome data missing; these are distinct classes. Cutoff, actual readiness, actual departure and full on-time fulfilment are separate fields; for example, a trailer can depart on time without carrying every slot.
- **Decision records:** what was known and when (`KnowledgeSnapshot`), recommendations, approvals and actual outcomes are distinct records, never merged or overwritten.

**Shared IDs.** Outside-plant records (TMS ETA, customer order and shipment IDs) use the same IDs from the simulator's initial feeds onward (PROJECT-PLAN step 1), not only from the scripted baseline. A knowledge graph comes later (PROJECT-PLAN step 5) and reuses those IDs.

## 7. Separate case S2: inbound ETA risk (`S2-INBOUND-DELAY`)

A separate static case on the same 08:00 snapshot **without S1** (Cell A running). It is not a second clock, and S1+S2 combined is not modelled.

Inbound `ASN-IN-55120`, 48 blowers from `SUP-VENTA`. `MSG-S2-01`: trailer held at a weigh station; TMS ETA 08:30 → **10:40**. Dock-to-stock = unload 10 + receipt scan 5 + inspection and QMS release 10 + putaway 5 = **30 min**, so WMS-released stock moves from 09:00 → **11:10**.

Demand: `SHP-1020` premium 12, covered by the 12 available blowers. `SHP-1120` premium 12 on Cell A, cutoff 11:20 → latest run start 11:20 − 10 staging − 24 run = **10:46** → blowers released by 10:46 − 20 kitting = **10:26**.

| Check | Result |
|---|---|
| Naive: ETA 10:40 ≤ run start 10:46 | true, **wrong**: a truck at the gate is not usable stock |
| Released: 11:10 ≤ 10:26 | **false, short by 44 min** |
| Original plan: 09:00 ≤ 10:26 | true |

Conflict rule 6: a TMS ETA is a forecast and never counts as available stock. Not assumed: no hold release, no expedite booked, no `SHP-1120` sequence change.

## 7a. Follow-on case S3: a delivered lot fails receiving (`S3-LOT-FAILS-RECEIVING`)

Static case on the 08:00 snapshot **alone**: no S1 (both cells running), no S2 (blowers on time), no S4. Data in [`plant/review-cases.json`](../plant/review-cases.json).

**Trigger 08:00.** `ASN-IN-55210`, 24 premium harnesses (`CMP-HARN-PREM`, lot `LOT-HP-7731`, `SUP-HARNCO`). Trailer at dock 07:35 + unload 10 + receipt scan 5 + inspection 10 = **08:00**: the inspector finds **revision B**; ERP requires **revision C** (ECN-HRN-031). QMS opens hold `HLD-HRN-0800`.

| Location | On hand | Quarantine | Reserved | Available |
|---|---|---|---|---|
| `WH-SM` (unchanged from base) | 18 | 2 (`HLD-HRN-0907`, open) | 0 | 16 |
| `REC-1` (rejected lot) | 24 | 24 (`HLD-HRN-0800`, open) | 0 | **0** |

**Delivered and on hand isn't the same as available.** Naive check: 42 on hand − 12 for `SHP-1020` ≥ 12 for `SHP-1120` → true, and **wrong**. Correct check: 16 available − 12 = 4 → **short 8** for `SHP-1120`. Need-by is the same arithmetic as S2: run start 11:20 − 10 − 24 = 10:46, released by **10:26**.

**Candidate sources.** A source passes only if it clears all six checks: revision C, no *open* hold (a closed hold is fine), QMS-released, source PPAP-approved, released by 10:26, and enough quantity.

| # | Source | Fails | Verdict |
|---|---|---|---|
| C1 | Rejected lot `LOT-HP-7731` at `REC-1` | revision, open hold, not released | reject |
| C2 | 2 held units in `WH-SM` | open hold, not released, qty | reject |
| **C3** | **`LOT-HP-7702` at `WH-OVF` (off-site overflow warehouse, same plant), rev C, 20 released; old hold `HLD-HRN-0702` CLOSED** | none | **propose** |
| C4 | Next supplier ASN `ASN-IN-55260`, ETA 10:50 (forecast) | not released; 10:50 + 30 = 11:20 > 10:26 | reject |
| C5 | Rev C lot from `SUP-WIRX` at `WH-OVF` | PPAP submitted, not approved | reject |

**Proposed transfer** (proposal only): 8 units from C3. Lead = pick/load 15 + shuttle 25 + unload/scan/lot-and-revision verify/put-away 20 = **60 min**, with no re-inspection because the lot is already QMS-released. **Latest approval 09:26.** If the materials manager approves at 08:20, the stock is released at 09:20, with **66 min slack**. `WH-SM` then holds 24 available, covering 12 + 12 with **margin 0**. The WMS transfer order is a later write that needs human approval.

**Not assumed:** no use of the rev B lot (deviation or otherwise); FlowState never dispositions or releases a hold; no ETA counted as stock; no unqualified source; no supplier-cancellation or alternate-source workflow (backlog, 7c); no `SHP-1120` sequence change.

## 7b. Follow-on case S4: roster double booking (`S4-ROSTER-DOUBLE-BOOKING`)

Static case on the 08:00 snapshot **alone**: **both cells are mechanically healthy**, so S1's WIP hold doesn't apply. The constraint is people.

**Trigger 08:00.** `OPR-A3` leaves Cell A for mandatory safety recertification `TRN-SAFE-07`, 08:00–09:15 (not movable), but the roster also had them on Cell A all shift. Cell A drops to 4 operators. Every routing is balanced for **5 operators minimum**, so a cell with 4 doesn't run; it stops at a safe point. Cell A still has 4 vent-certified operators (premium needs 2). Two deadlines: **`SHP-0920` cutoff 09:20** and **`SHP-1020` cutoff 10:20**; staging takes 10 min.

| Cell | Remaining work from 08:00 |
|---|---|
| A (recipient) | `SHP-0920` premium 12 (24 min), then `SHP-1020` premium 12 (24 min) |
| B (donor) | `SHP-0920`: changeover HEAT→BASE 6 + base 12 (24) → **safe pause point 08:30**; then `SHP-1020`: base 12 (24) + changeover 6 + heat 12 (24) = **54 min** |

**Who can be loaned.** Rebalanced, Cell A's vacancy is OP50 (trim). Only `OPR-B2` holds a **current** Cell A qualification that covers OP50. B1, B4 and B5 have none, and B3's has expired. B2 isn't vent-certified, so both of B's vent-certified operators stay home. With B2 gone, B has 4 operators and **must pause**. Handover takes 5 min each way.

**Loan window, from both cells' remaining run time and cutoffs:**
- Leave B **no earlier than 08:30**: B's `SHP-0920` batch ends then, a safe pause.
- Cell A must start by 09:20 − 10 − 24 = **08:46**, so B2 leaves B **by 08:41**.
- B must resume by 10:20 − 10 − 54 = **09:16**, so B2 leaves A **by 09:11**.
- Time away from B: at least 5 + 24 + 5 = 34 min, at most 09:16 − 08:30 = **46 min**.

| Option | Loan | `SHP-0920` ready | `SHP-1020` ready | Result |
|---|---|---|---|---|
| Baseline | none; A waits for OPR-A3 (runs 09:15–10:03) | 09:49, **−29** | 10:13, +7 | **first misses** |
| **Short loan** | B2 leaves B 08:30, on A 08:35–08:59, B resumes 09:04 (34 min away) | 09:09, **+11** | 10:08, **+12** | **both made** |
| Overlong loan | B2 kept on A until OPR-A3 returns at 09:15, B resumes 09:20 (50 min away) | 09:09, +11 | 10:24, **−4** | saves first, misses second: **not a full recovery** |

The overlong loan is the tempting one ("just bridge until A3 is back"), and it fails: B2 must leave Cell A by 09:11, before A3 returns, so Cell A sits idle 08:59–09:15 under the short loan.

**Control boundary.** FlowState only **recommends**. It sends no PLC or HMI commands (`plc_writes: []`). Team leaders pause and restart Cell B and rebalance stations under local procedure. Two approvals are needed: the **production supervisor** approves the staffing move (loan, minimum crew, qualification), and the **materials manager** approves the recovery plan.

## 7c. Gating and backlog

- **Gate:** S3 and S4 are **demo follow-ons**. Nobody builds them until S1 passes its acceptance tests end to end (acceptance tests in PROJECT-PLAN §4i, gate in §3). The MVP scope stays the same: S1 machine outage plus the inbound delay case. There are exactly 2 cells and 3 SKUs, and only one incident at a time.
- **Backlog (documented, not built or tested):**
  - `BL-SUPPLIER-CANCEL`: a supplier cancels a confirmed delivery. The only recovery allowed is an already-approved alternate source (PPAP-approved for the part, revision and OEM) or a QMS-released stock transfer.
  - `BL-OEM-REVISION-RELEASE`: the downstream OEM confirms a release revision. FlowState replans only against the OEM-confirmed revision, never a draft.

## 8. Systems, ownership and data flow

Layering follows ISA-95 [2]. FlowState is a level-4 **read-only consumer**.

| System | ISA-95 | Owns / system of record for |
|---|---|---|
| OT: PLC, HMI, SCADA, nutrunner, EOL testers | 0–2 | Real-time machine state, interlocks, measured torque and test results |
| EDGE (OPC UA client per cell) | 2–3 boundary | Mapping OPC UA nodes [3] to UNS topics with context; not a record |
| UNS (MQTT broker + namespace) | cross-level | Distribution of current state and events [4][6]; **not a system of record** |
| Historian | 2–3 | Process history |
| MES | 3 | Sequence and routing execution, kit check, serials, genealogy, WIP, release status |
| ERP | 4 | Item and BOM master, schedule agreement and price, book stock, POs |
| WMS | 3 | Physical stock and status, reservations, racks/positions, dock, receiving |
| TMS | 4 | Carriers, trailers, appointments, ETA forecasts, dispatch |
| EDI gateway | 4 | 830/862/866 in, 856 out: what the OEM asked for |
| QMS | 3–4 | Holds, nonconformance, qualification, golden samples |
| CMMS | 3 | Assets, work orders, restore estimates |
| FlowState (proposed) | 4, reads only | Its own recommendations and decision log; **no equipment control** |

The EDI messages use ANSI X12 transaction sets [5]: 830 planning schedule, 862 shipping schedule, 866 production sequence and 856 advance ship notice (ASN). In this slice they are normalized mock projections of those transactions, not X12 syntax.

**Flow:** PLC/HMI → SCADA → OPC UA server → edge client → MQTT/UNS (`lss/port-alder/...`) → historian and read-only consumers (FlowState, dashboards). Business systems (MES, WMS, QMS, CMMS, TMS, EDI) also publish to the UNS. The Unified Namespace idea follows the public teaching of Walker Reynolds (IIoT University) [6][7]; naming the source implies no endorsement by him of FlowState, or by FlowState of any vendor.

**Conflict priority (rank order).** 1 OT state wins on "running now"; a schedule or CMMS estimate never overrides a PLC `DOWN`. 2 QMS hold makes stock/WIP unusable. 3 WMS physical beats ERP book. 4 MES execution beats ERP planned. 5 EDI 866 is the OEM's and is never rewritten. 6 TMS ETA is a forecast, never stock.

These are domain-specific checks, each applied only to the question its owner is the authority for; they are never a blanket hierarchy across systems. If the authoritative source is stale or absent (including critical quality state such as QMS holds), the value is **unknown** and blocks a confident feasibility result. Equipment stays under local control throughout. FlowState requests a source refresh, keeps the audit trail, and revalidates every affected input before any approved write.

**ID chain.** `oem_seq` → slot (EDI→MES) → serial → SKU (MES) → component (ERP) → stock record and hold (WMS/QMS); slot → rack/position (WMS) → shipment (WMS/TMS) → ASN 856 (EDI); cell → asset (CMMS) → OPC UA node and UNS topic (EDGE), e.g. `AST-NR-A` → `ns=3;s=CellA.OP40.Nutrunner.State` → `lss/port-alder/assembly/cell-a/op40/nutrunner/state`.

## 9. Scoped mock contracts (UNS envelope, freshness, approval)

These are the contracts phase 2 mocks must honour. They are scoped to this slice and built to be reliable under redelivery, replay, staleness and clock skew.

**Envelope:** `event_id`, `idempotency_key`, `producer`, `topic`, `source_ts`, `ingest_ts`, `seq`, `quality` (`GOOD` / `UNCERTAIN` / `BAD`, mirroring OPC UA status [3]), `schema`, `payload`. QoS 1 (at-least-once, so duplicates are expected) and retained state topics [4]. Clock skew tolerance 5 s.

**Rules, applied in order:** `REJECT_DUPLICATE` (key already processed) → `REJECT_CLOCK_SKEW` (source_ts > 5 s in the future) → `REJECT_OUT_OF_ORDER` (seq not above last accepted for producer+topic) → `REJECT_STALE` (age > topic `max_age_s`; kept for history, not current state) → `ACCEPT_UNCERTAIN` (quality not GOOD: shown, never treated as fact) → `ACCEPT`.

| Topic (under `lss/port-alder/`) | Owner | Max age | Retained |
|---|---|---|---|
| `assembly/cell-a/state`, `.../op40/nutrunner/state`, `assembly/cell-b/state`, `.../count` | OT (via EDGE) | 15 s | yes |
| `assembly/cell-b/op60/eol/result` | OT | 30 s | no |
| `mes/serial/released` | MES | 60 s | no |
| `qms/hold` | QMS | 300 s | yes |
| `wms/stock/CMP-BLOWER-VENT`, `wms/rack/RK-101` | WMS | 120 s | yes |
| `cmms/workorder/WO-7781` | CMMS | 900 s | yes |
| `tms/inbound/ASN-IN-55120/eta` | TMS | 900 s | yes |
| `edi/866/normalized` | EDI | 3600 s | yes |
| `flowstate/recommendation` | FlowState | 300 s | yes; informational only, **no command topics** |

**Worked events, evaluated at 08:00:20:** E1 Cell A `DOWN`, seq 5013 → ACCEPT · E2 same key (QoS 1 redelivery) → REJECT_DUPLICATE · E3 seq 5011 `RUNNING` (edge buffer replay) → REJECT_OUT_OF_ORDER · E4 WMS blower stock from 07:58:00, 140 s > 120 s → REJECT_STALE, re-read WMS · E5 Cell B count, OPC UA status not Good → ACCEPT_UNCERTAIN · E6 TMS ETA stamped 08:00:40 → REJECT_CLOCK_SKEW.

**Approval boundary** (*D-004*). At review stage FlowState writes nothing and controls no equipment. Later writes, each needing explicit human approval: MES schedule change, WMS reservation, TMS expedite request, OEM notice draft. Nothing ever writes to PLCs, the 866 sequence or QMS holds.

## 10. What the tests check

`python3 -B -m unittest discover -s plant/tests -v` (stdlib only). `test_virtual_plant.py` has 36 tests, unchanged: scope counts; referential integrity; one module per slot; rack positions follow the original order; rack, lane and trailer capacity; routing qualification and changeover breakdown; inventory balance and binding blower; WIP not counted; S1 timeline, slack, approval deadline and +7 min miss; S2 dock-to-stock and 44 min shortfall; event rule verdicts; no FlowState control or command topics; illustrative money arithmetic.

`test_review_cases.py` has 22 tests: 2 cells / 3 SKUs / no simultaneous incidents; S1 and S2 values untouched; backlog not built. For S3: receiving timeline, stock balance, delivered ≠ available, the naive check is wrong, need-by matches S2, transfer lead and latest approval, the six candidate checks are recomputed (a closed hold passes, an open hold blocks, every check rejects someone, exactly one source passes), transfer arithmetic. For S4: one qualified donor, a loan window derived from both cells' remaining run time and cutoffs, a minute-level crew-gated schedule that reproduces baseline / short / overlong results, handover and safe pause, no PLC writes, and two approvals.

## 11. Review gate

Phase 2 (simulator, mock MES/WMS/TMS/EDI services, UNS broker, agents, UI) **stays blocked** until Jing accepts or amends *D-013*. Questions for review: is one LH-only, one-OEM slice enough to freeze contracts? Are the conflict-priority ranks right? Is the 08:20 approval deadline the right human decision point?

*D-014* adds only review artifacts (S3/S4 fixture and tests, this brief, a static storyboard). It doesn't unblock phase 2. A simulator needs its own scope and go-ahead.

*D-015* (Accepted) gives the simulator its scope (section 6a, PROJECT-PLAN step 1). *D-016* records Jing's review: the storyboard and plant are approved, and only the Line A simulation is authorized.

## Sources

[1] https://www.sec.gov/Archives/edgar/data/842162/000084216226000011/lear-20251231.htm

[2] https://www.isa.org/standards-and-publications/isa-standards/isa-95-standard

[3] https://reference.opcfoundation.org/specs/OPC-10000-1/full

[4] https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html

[5] https://x12.org/products/transaction-sets

[6] https://www.iiot.university/uns-workshop

[7] https://www.iiot.university/podcasts/4-0-solutions-podcast/episodes/2149022216

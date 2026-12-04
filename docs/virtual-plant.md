# Virtual plant v0.1 (review slice)

**Status:** Review-stage proposal, *D-013* (Proposed). Not approved. **Phase 2 (simulator, mock services, agents) is blocked until Jing reviews this slice.**
**Files:** fixture [`plant/virtual-plant.json`](../plant/virtual-plant.json) (`VP-PA-REVIEW-0.1`) · checks [`plant/tests/test_virtual_plant.py`](../plant/tests/test_virtual_plant.py) · architecture map [`virtual-plant.html`](virtual-plant.html) (offline, open in a browser).

Everything here is fictional: plant, enterprise, OEM, supplier, part numbers, prices and contract terms. It is a **static 08:00 snapshot** on one nominal day (plant local time). No clock, simulator, broker, API, agent or live integration exists or is implied. The JSON is the source of truth; if this page and the JSON disagree, the JSON wins and this page is wrong.

## 1. Why this slice

FlowState's MVP needs one believable plant before any agent is built (*D-003*, *D-011* Track A1). Seat modules are a typical just-in-sequence (JIS) Tier-1 product; a public seating supplier's annual report is the industry context [1]. No figure from [1] is used in the fixture.

This slice is the **first reviewed subset** of PROJECT-PLAN A1, not a replacement. A1 still targets about 30 part numbers, 2 lines, 2 OEMs, a 2-day sequence, 20+ seeded variants and about 40 messages.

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

**Follow-on.** Cell B alone makes 30/h vs OEM demand 36/h, and S1 uses all 12 released blowers, so `SHP-1020` premium is at risk unless Cell A recovers or blowers are released. Out of scope here.

**Illustrative money** (synthetic, arithmetic only, says nothing about willingness to pay): `SHP-0920` value USD 27,420 (premium USD 10,920); changeover labor 7 people × 10 min × USD 52/h = USD 60.67; line-disruption clause C-5 USD 300/min after the OEM buffer.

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

`python3 -m unittest discover -s plant/tests -v` (stdlib only, 36 tests): scope counts; referential integrity; one module per slot; rack positions follow the original order; rack, lane and trailer capacity; routing qualification and changeover breakdown; inventory balance and binding blower; WIP not counted; S1 timeline, slack, approval deadline and +7 min miss; S2 dock-to-stock and 44 min shortfall; event rule verdicts; no FlowState control or command topics; illustrative money arithmetic.

## 11. Review gate

Phase 2 (simulator, mock MES/WMS/TMS/EDI services, UNS broker, agents, UI) **stays blocked** until Jing accepts or amends *D-013*. Questions for review: is one LH-only, one-OEM slice enough to freeze contracts? Are the conflict-priority ranks right? Is the 08:20 approval deadline the right human decision point?

## Sources

[1] https://www.sec.gov/Archives/edgar/data/842162/000084216226000011/lear-20251231.htm

[2] https://www.isa.org/standards-and-publications/isa-standards/isa-95-standard

[3] https://reference.opcfoundation.org/specs/OPC-10000-1/full

[4] https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html

[5] https://x12.org/products/transaction-sets

[6] https://www.iiot.university/uns-workshop

[7] https://www.iiot.university/podcasts/4-0-solutions-podcast/episodes/2149022216

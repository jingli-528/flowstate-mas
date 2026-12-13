# flowstate-mas

**FlowState** is a multi-agent line-down recovery system for automotive Tier-1 supplier plants. When an inbound part is late or a machine goes down, it traces the impact, generates recovery options, verifies them with a constraint solver, costs them against freight and OEM contract terms, and hands the plant materials manager a ranked plan to approve and execute.

Built as a project for Mahesh Yadav's AI PM course (Maven).

- [PRD.md](PRD.md): product requirements document (v0.1)
- [PROJECT-PLAN.md](PROJECT-PLAN.md): MVP build plan, one sequential track (draft)
- [docs/decision-log.md](docs/decision-log.md): product decisions, alternatives and revision history
- [docs/self-evaluation.md](docs/self-evaluation.md): idea and PRD checklist results
- [docs/virtual-plant.md](docs/virtual-plant.md): virtual plant v0.1 review slice (fixture [plant/virtual-plant.json](plant/virtual-plant.json), checks in [plant/tests/](plant/tests/), offline architecture map [docs/virtual-plant.html](docs/virtual-plant.html)); proposed in D-013
- [docs/review-storyboard.html](docs/review-storyboard.html): static, offline demo storyboard ("Meet the plant", live view, agent swimlane, gated follow-on cases S3/S4 from [plant/review-cases.json](plant/review-cases.json)); a UX preview, not a simulation; proposed in D-014

## Line A replay (S1, Cell A down)

Deterministic, stdlib-only replay of S1 from the healthy 08:00 state ([plant/line_a_replay.py](plant/line_a_replay.py); design in [docs/virtual-plant.md](docs/virtual-plant.md) §6a). Run from the repo root; each command prints JSON.

```sh
python3 -B -m plant.line_a_replay no_fault
python3 -B -m plant.line_a_replay recovery --approve-at 08:20
python3 -B -m plant.line_a_replay no_action
python3 -B -m plant.line_a_replay recovery --approve-at 08:20 --extra-delay-min 7
python3 -B -m unittest discover -s plant/tests -v
```

## Shared-world browser preview (step 2a, loopback only)

Open `http://127.0.0.1:8765/` after starting the local server. The stdlib preview uses one synthetic 08:00–17:00 demo window and one replay clock for both lines, inbound loads, the Tier 2 hold and the sister plant commitment. It starts frozen on the normal path. Choose an injection and response, then start the run. Pause, resume, reset and speed controls operate the replay. The browser gets a point-in-time snapshot and cursor-ordered events over SSE at `/api/world/stream`.

```sh
python3 -B -m plant.line_a_server
python3 -B -m plant.shared_world all --summary
python3 -B -m unittest discover -s plant/tests
```

The server accepts loopback addresses only. The shared-world version is local and undeployed. The current private VPS release, merge commit `62d580b`, serves the standalone S1 preview at `/` and T2 at `/tier2`. Simulation controls have no plant write path. The trace, eval and agent gates remain in the project plan.

Line A builds 120 premium modules on `WO-A-001` for `OUT-0920`. Line B uses independent base kits and, on every path, completes all 90 modules on `WO-B-001` at 11:30 and stages `OUT-0944` at 11:50 for its 12:00 cutoff.

| Path | Line A stopped (min) | Outbound ready | 15:30 cutoff | Units unfinished at 17:00 |
|---|---:|---|---|---:|
| Normal | 0 | 15:20 | Met | 0 |
| Line A equipment fault | 300 | — | Missed | 90 |
| Primary trailer delay | 45 | 16:05 | Missed | 0 |
| Tier 2 hold, wait | 270 | — | Missed | 75 |
| Tier 2 hold, regular | 90 | 16:50 | Missed | 0 |
| Tier 2 hold, express | 0 | 15:20 | Met | 0 |
| Tier 2 hold, sister spare | 210 | — | Missed | 45 |

The 09:10 Tier 2 notice identifies its motor lot. The 09:45 Tier 1 confirmation links that lot to the inbound load and reveals a 75-part shortage with no-action run-out at 12:30. Response forecasts assume approval at 09:45. When the scripted express approval executes at 10:00, its usable-parts forecast is 12:10, compared with 11:55 in the decision-time table. The express deadlines are 10:20 to avoid a stop and 10:30 to meet cutoff. The sister shuttle moves 30 spare parts and preserves the donor's 40-part commitment.

## Regression-only Line A browser preview

`/line-a` (also `/index.html`) serves the original S1 dashboard with its own `/api/stream` and replay controls. The original S1 CLI above and this view preserve the original scenario and timings for regression checks.

## Regression-only Tier 2 supplier-lot hold replay (T2)

This is a separate, synthetic, deterministic scenario ([plant/tier2_replay.py](plant/tier2_replay.py), fixture [plant/tier2-supplier-hold.json](plant/tier2-supplier-hold.json); plan in [PROJECT-PLAN.md](PROJECT-PLAN.md) §4f, decision *D-020*). A Tier 2 supplier puts a component lot on hold at 09:00 (the notice is ingested at 09:05). The local impact becomes known only when the Tier 1 supplier's lot confirmation is ingested at 09:15. Two plants' commitments are at stake: the local plant needs 12 kitted parts by 12:00, and the donor plant has its own commitment of 8. T2 adds to S1 and S2; it does not replace either. The original fixture remains a regression reference for the D-020 comparison case. Everything in the fixture is invented, and the rates are illustrative.

```sh
python3 -B -m plant.tier2_replay all --summary          # four options, compact outcomes
python3 -B -m plant.tier2_replay express_replacement --approve-at 09:35
python3 -B -m plant.tier2_replay full_transfer --as-of 09:14   # events visible at 09:14 only
python3 -B -m unittest plant.tests.test_tier2_replay plant.tests.test_tier2_server -v
```

Outcomes at the default scripted 09:30 approval:

| Option | Local | Donor | Cost (synthetic) |
|---|---|---|---|
| `full_transfer` | met (kitted 11:50) | short 4 | $600 |
| `spare_transfer` | short 4 | met | $500 |
| `express_replacement` | met (kitted 11:55; approve by 09:35) | met | $3,320 |
| `wait` | short 8 | met | $0 |

**Point-in-time review.** With the preview server running locally, open `http://127.0.0.1:8765/tier2`. Pick an option and move the as-of time between 09:00 and 13:00. Each view is computed on request from what was available at that time (`GET /api/tier2?option=…&as_of=HH:MM`). Before 09:15 the impact is `unknown`. This page is **not a live UNS stream**: no SSE, no replay clock, and no effect on the Line A session.

**Not included.** No Tier 3, no full shift, no agents, LLM, graph, solver, external API or writes. The approval is scripted. The replay is a deterministic calculator; the constraint solver decides feasibility only once the step 3a tools exist.

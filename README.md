# flowstate-mas

**FlowState** is a multi-agent line-down recovery system for automotive Tier-1 supplier plants. When an inbound part is late or a machine goes down, it traces the impact, generates recovery options, verifies them with a constraint solver, costs them against freight and OEM contract terms, and hands the plant materials manager a ranked plan to approve and execute.

Built as a project for Mahesh Yadav's AI PM course (Maven).

- [PRD.md](PRD.md): product requirements document (v0.1)
- [PROJECT-PLAN.md](PROJECT-PLAN.md): MVP build plan, one sequential track (draft)
- [docs/decision-log.md](docs/decision-log.md): product decisions, alternatives and revision history
- [docs/self-evaluation.md](docs/self-evaluation.md): idea and PRD checklist results
- [docs/virtual-plant.md](docs/virtual-plant.md): virtual plant v0.1 review slice (fixture [plant/virtual-plant.json](plant/virtual-plant.json), checks in [plant/tests/](plant/tests/), offline architecture map [docs/virtual-plant.html](docs/virtual-plant.html)); proposed in D-013
- [docs/review-storyboard.html](docs/review-storyboard.html): static, offline demo storyboard ("Meet the plant", live view, agent swimlane, gated follow-on cases S3/S4 from [plant/review-cases.json](plant/review-cases.json)); a UX preview, not a simulation; proposed in D-014

## Shared-world browser preview (step 2a, loopback only)

Open `http://127.0.0.1:8765/` after starting the local server. The stdlib preview uses one synthetic 08:00–17:00 demo window and one replay clock for both lines, inbound loads, the Tier 2 hold and the sister plant commitment. It starts frozen on the normal path. Choose an injection and response, then start the run. Pause, resume, reset and speed controls operate the replay. The browser gets a point-in-time snapshot and cursor-ordered events over SSE at `/api/world/stream`.

```sh
python3 -B -m plant.line_a_server
python3 -B -m plant.shared_world all --summary
python3 -B -m unittest discover -s plant/tests
```

The server accepts loopback addresses only. Simulation controls have no plant write path. The trace, eval and agent gates remain in the project plan.

**Deployment status.** The private VPS runs merge commit `d877208`: the shared world at `/` plus the old standalone routes (`/line-a`, `/tier2` and their APIs). The cleanup described below (*D-022*) is in this branch only and is **not deployed**; deploying it needs Jing's separate approval.

The shared world is the only runnable simulation in the current tree (decision *D-022*). The standalone Line A (S1) and Tier 2 (T2) replays, their CLIs and browser views were removed; they remain in git history. Old bookmarks to `/line-a`, `/index.html` and `/tier2` redirect to `/`, and their old API paths (`/api/state`, `/api/meta`, `/api/stream`, `/api/control`, `/api/tier2`) return 404. The historical fixtures [plant/virtual-plant.json](plant/virtual-plant.json), [plant/review-cases.json](plant/review-cases.json) and [plant/tier2-supplier-hold.json](plant/tier2-supplier-hold.json) remain, as do the virtual-plant and review-case model tests; the shared-world tests check that the virtual-plant and Tier 2 fixtures stay unchanged. The launch module keeps its historical name, `plant.line_a_server`, so existing launch commands still work. Nothing here changes the `d877208` deployment.

The step 1 (S1) and Tier 2 gates are checked against the shared-world outcomes below, with the determinism and no-leak standards in [PROJECT-PLAN.md](PROJECT-PLAN.md) §4g. The standalone S1 and T2 numbers (plan §4e, §4f) are kept as historical reference only.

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

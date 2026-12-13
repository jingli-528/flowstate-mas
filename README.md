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

## Line A browser preview (step 2a, loopback only)

A private browser preview of the S1 replay ([plant/line_a_server.py](plant/line_a_server.py), [plant/line_a_live.py](plant/line_a_live.py), UI in [plant/web/](plant/web/); plan in [PROJECT-PLAN.md](PROJECT-PLAN.md) §4e). The base S1 preview is on review branch `hermes/line-a-browser-preview` (commit `7c06004`), not on `main`; that exact commit is privately deployed on the VPS. (The S1 replay CLI above is on `main`.) Any changed version, including the `/tier2` review below, is **not deployed** until Jing approves it separately. The commands below run it locally. Stdlib only, no build step.

```sh
python3 -B -m plant.line_a_server                  # http://127.0.0.1:8765/
python3 -B -m plant.line_a_server --port 9000 --speed 120
```

- `--host` accepts only `127.0.0.1`, `localhost` or `::1`; any other address is refused. Requests with a non-loopback `Host` header get 403. For a remote look, use an SSH tunnel (`ssh -L 8765:127.0.0.1:8765 <host>`) rather than changing the bind address.
- `--speed` sets simulated seconds per wall-clock second (default 60).
- The feed is a **simulated UNS driven by the replay**, sent to the browser over SSE (`/api/stream`). There is no MQTT broker and no live plant data.
- Controls only drive the simulation: start a path (`no_fault`, `no_action`, `recovery`, `recovery_late`), pause, resume, reset, change speed, and withhold a topic. There is no approval or write path; the 08:20 approval in the recovery paths is scripted.

States to check during review:
- **Run:** `initial` (healthy 08:00, clock frozen until start), `running`, `paused`, `complete`. Reset starts a new run ID.
- **Topic freshness:** each topic is `fresh` or `stale`. A withheld topic turns stale; it never shows as healthy.
- **Connection:** after a dropped connection the browser reconnects from its last event ID and gets a snapshot and then each later event once. If the run is unknown or the cursor has a gap, the server sends `degraded` and the dashboard shows it instead of resuming.

Passing this review does not meet the step 2 gate or open step 3.

## Tier 2 supplier-lot hold replay (T2, cross-company comparison scenario)

This is a separate, synthetic, deterministic scenario ([plant/tier2_replay.py](plant/tier2_replay.py), fixture [plant/tier2-supplier-hold.json](plant/tier2-supplier-hold.json); plan in [PROJECT-PLAN.md](PROJECT-PLAN.md) §4f, decision *D-020*). A Tier 2 supplier puts a component lot on hold at 09:00 (the notice is ingested at 09:05). The local impact becomes known only when the Tier 1 supplier's lot confirmation is ingested at 09:15. Two plants' commitments are at stake: the local plant needs 12 kitted parts by 12:00, and the donor plant has its own commitment of 8. T2 adds to S1 and S2; it does not replace either. It is a gate the MAS and graph comparisons must pass before they're judged. Everything in the fixture is invented, and the rates are illustrative.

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

**Not included.** No Tier 3, no full shift, no agents, LLM, graph, solver, external API or writes. The approval is scripted. The replay is a deterministic calculator; the constraint solver decides feasibility only once the step 3a tools exist. It is **not deployed**.

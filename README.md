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

A private browser preview of the S1 replay ([plant/line_a_server.py](plant/line_a_server.py), [plant/line_a_live.py](plant/line_a_live.py), UI in [plant/web/](plant/web/); plan in [PROJECT-PLAN.md](PROJECT-PLAN.md) §4e). It is **built but not deployed**: it runs on your own machine and is not hosted anywhere. Stdlib only, no build step.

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

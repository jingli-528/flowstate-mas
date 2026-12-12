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

# flowstate-mas

**FlowState** is a multi-agent line-down recovery system for automotive Tier-1 supplier plants. When an inbound part is late or a machine goes down, it traces the impact, generates recovery options, verifies them with a constraint solver, costs them against freight and OEM contract terms, and hands the plant materials manager a ranked plan to approve and execute.

Built as a project for Mahesh Yadav's AI PM course (Maven).

- [PRD.md](PRD.md): product requirements document (v0.1)
- [PROJECT-PLAN.md](PROJECT-PLAN.md): MVP build plan, split into two tracks (draft)
- [docs/decision-log.md](docs/decision-log.md): product decisions, alternatives and revision history
- [docs/self-evaluation.md](docs/self-evaluation.md): idea and PRD checklist results
- [docs/virtual-plant.md](docs/virtual-plant.md): virtual plant v0.1 review slice (fixture [plant/virtual-plant.json](plant/virtual-plant.json), checks in [plant/tests/](plant/tests/), offline architecture map [docs/virtual-plant.html](docs/virtual-plant.html)); proposed in D-013
- [docs/review-storyboard.html](docs/review-storyboard.html): static, offline demo storyboard ("Meet the plant", live view, agent swimlane, gated follow-on cases S3/S4 from [plant/review-cases.json](plant/review-cases.json)); a UX preview, not a simulation; proposed in D-014

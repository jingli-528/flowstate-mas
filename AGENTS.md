# FlowState: rules for AI agents

These rules apply to every agent working in this repo: Hermes (the VPS agent), Claude Code and Codex. `CLAUDE.md` imports this file.

## The project
FlowState is a multi-agent line-down recovery system for automotive Tier-1 supplier plants. Read these before changing anything:
- [README.md](README.md): what it is
- [PRD.md](PRD.md): requirements
- [PROJECT-PLAN.md](PROJECT-PLAN.md): MVP build plan
- [docs/decision-log.md](docs/decision-log.md): product decisions

Key product rules come from the decision log. The most important is *D-004*: the solver decides feasibility, not the LLM, and every write needs human approval.

## Workflow (Hermes)
1. Run `git pull` on `main`, then create a branch: `git switch -c hermes/<short-task-name>`.
2. A coding agent (see the next section) edits the code and runs the tests.
3. **Hermes** commits, pushes the branch (`git push -u origin <branch>`) and opens a pull request with `gh pr create`. The PR description says what changed, why, how it was tested, and which coding agent did the work.
4. **Never** push to `main`, merge a PR, force-push or rewrite history. Jing reviews and merges.
5. Keep each task small enough to review in one sitting.

## Coding agents: Claude Code first, then Codex
1. **Start with Claude Code**, run inside the repo:
   `claude -p "<task>"`
2. **Switch to Codex when Claude Code hits its usage limit.** The signs are output such as "usage limit reached", "limit will reset at …", "rate limit" or "out of usage". When you see one:
   1. Commit what's done so far on the branch: `git add -A && git commit -m "wip: <task> (handoff to Codex)"`.
   2. Run Codex on the same task, continuing from the branch:
      `codex exec --full-auto "<same task>. Continue from the current branch state: read git log and git diff main first."`
   3. Note the handoff in the PR description, e.g. "Claude Code hit its limit; Codex finished from commit <sha>".
3. **If Codex is limited too:**
   1. Push the WIP branch.
   2. Stop and tell Jing on Discord, giving both reset times.
   3. Don't retry in a loop.
4. **"Overloaded" or server errors (5xx) aren't a usage limit.** Wait a few minutes and retry Claude Code once before switching.
5. **Usage is shared.** Codex and Hermes both use the ChatGPT Plus allowance, so after a switch keep tasks small.
6. Never use `--dangerously-skip-permissions`, or Codex's `--dangerously-bypass-approvals-and-sandbox`.

## Decisions
- **Product decisions** go in [docs/decision-log.md](docs/decision-log.md), in its existing format:
  - next `D-0xx` ID, a row in the index table, and an entry with Context, Options considered, Decision, Rationale, Trade-offs and Revisit trigger
  - append-only: never edit or delete old entries; supersede them
- **A copy** also goes in the PM brain at `~/pm-brain/30 Decisions/`, following that repo's `AGENTS.md` (`machine: vps`).
- If you're unsure whether something is a decision, ask Jing.

## Never
- Commit `.docx` or `.xlsx` files. They're course materials kept local; see `.gitignore`.
- Commit secrets, tokens or `.env` files.
- Work outside this repo, or change GitHub settings.

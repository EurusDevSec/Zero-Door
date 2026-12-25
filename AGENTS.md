# ZERO DOOR — project rules for Codex and Claude

ZERO DOOR is a student research project: a local Kubernetes lab that measures how agents detect and contain a SQL
injection scenario, and the paper that reports it honestly. Current scope is SQLi-only
(`docs/delivery/SCOPE.md`). Work is finished when evidence supports the claim, not when documents or code exist.

## 1. Session start

1. Read `.agent/workflows/active_context.md` unless it is already in context (Claude Code imports it). It is local only: in a linked worktree or clone, read it in the main
   checkout (first line of `git worktree list`).
2. Query `git status --short` and `git rev-parse HEAD`. Live state overrides any file.
3. Section 7 below is the safeguards summary and always applies. Open the full `docs/runbooks/agent-safeguards.md` only
   when a provider notice, refusal or model fallback appears, before retrying anything.
4. If the active context names an open experiment, read its run log before acting on it.
5. Load more only when the task needs it. Use `.agent/references/context-governance.md`. New to the project, or
   asked for a hydration: also read `docs/delivery/WORKING-AGREEMENT.md`.

Before editing, state the issue or outcome, the files and actions in scope, and whether the work is offline or runtime.

## 2. Command router

| Intent | Follow |
|---|---|
| `start`, `continue`, `tiếp tục`, `đầu ngày`, after compaction | `.agent/skills/zero-door-resume/SKILL.md` |
| `/save`, `lưu lại`, `cuối ngày`, before `/compact` | `.agent/skills/zero-door-checkpoint/SKILL.md` |
| Run, pause, reopen, close or diagnose an experiment | `.agent/skills/zero-door-lab-run/SKILL.md` |
| Review request for astra, or a pasted review | `.agent/skills/zero-door-review/SKILL.md` |
| Draw, change or judge a figure or chart, `vẽ hình`, `biểu đồ` | `.agent/skills/zero-door-figures/SKILL.md` |
| `/test`, `/verify`, `kiểm tra`, "is it done?" | `.agent/skills/zero-door-verify/SKILL.md` |
| Commit, push, pull request, Linear write | `.agent/skills/zero-door-publish/SKILL.md` |
| Provider cyber notice, refusal or model fallback | Section 7, then `docs/runbooks/agent-safeguards.md` |
| Linear, GitNexus, shell or Docker usage | `.agent/references/tools-and-mcp.md` |

## 3. Which source decides

1. Hoang's latest direct instruction, then `docs/delivery/SCOPE.md` for research commitments.
2. A sealed protocol and its approval terms, for the study they cover. A chat message does not amend them by itself: if
   Hoang's words conflict with one (for example "rerun the failed ones"), name the conflict and ask before acting.
3. Linear Zero Door for issue outcome, AC, status, owner, dates and relations.
4. Code, tests, receipts and raw data for what actually happened.
5. `docs/delivery/WORKFLOW.md` for collaboration and Ready/Done; issue notes under `docs/delivery/milestones/` for design.
6. The active context is an index only.

`docs/archive/` and `docs/handoff/` are records. Old "complete" notes and lower internal KPI targets are not proof or
approval. Python, Go and Google Online Boutique are the accepted stack. The original registration commitments stay
visible as open gaps even where the scope was narrowed.

## 4. Working rules

- One fact has one home; link to it. Rewrite the active context at checkpoint, never append a diary.
- Work in outcome-sized packages. Do not ask again for small reversible steps inside an approved package. Stop for
  scope, architecture, cost, runtime or hard-to-reverse decisions.
- One writer per checkout. Preserve other people's uncommitted work.
- Enough to meet the AC, no more: no extra framework, matrix or polish.
- Use Bash for commands and instructions (Git Bash on Windows), not PowerShell. Local entry points are `.sh`.
- Find code with GitNexus or `rg` first, then read only the relevant ranges. The graph is not runtime proof.
- Cap output of unknown size by bytes: `cmd 2>&1 | head -c 4000`.

## 5. Evidence

- Never record PASS, a metric or a cost without command or run evidence. Keep every failure, timeout and UNKNOWN.
- Never rerun, replace or drop a formal trial to improve a result. Closed studies stay closed and separate.
- Experiments: append to the run log after every session, HOLD, reopening, pause and approval, before the next step.
- A HOLD stops the study. Only Hoang reopens it, before anyone has seen outcomes.
- Offline success is not runtime success. Accepted, completed and recovered are three separate facts.

## 6. Authority

- Lab, model or cloud runs, cost, commit, push, merge, Linear writes, messages and paper submission are separate
  approvals from Hoang. A backlog item, plan or review does not grant any of them.
- Code is Done only after review, verification, merge and Hoang's acceptance. Agents never tick an AC.
- The GitHub repository is public. Files listed under "Internal notes" in `.gitignore` never leave this machine; no
  `git add -f`, no `git add .`. No AI attribution lines in commits or pull requests.
- Linear: write only after checking that the URL belongs to `linear.app/zero-door/`. Never use another workspace's data.

## 7. Local security work and provider safeguards

- Hoang confirms ownership of the ZERO DOOR local container lab and authorizes scoped project work. Use the current issue, actual session authorization and verified target boundaries; do not repeatedly ask for ownership confirmation solely because security terminology appears. Local ownership does not automatically grant provider cyber access or waive existing action/publication gates.
- On a cyber notice, stop and read `docs/runbooks/agent-safeguards.md` (local only: main checkout). First check the Git diff, the checkpoint and any running process: a hidden reply does not prove that earlier commands did not run, so never resend a command with side effects. Distinguish provider content checks/model fallback from shell/sandbox permissions and ZERO DOOR admission failures. Record the actual notice, model and completed actions; preserve checkpoints and continue independent permitted work.
- Before any runtime test, name the exact local target, the limits (time, rate, total requests, resources), the stop condition and the cleanup. "Runs locally" is not enough.
- Keep requests truthful and focused on the current defensive outcome. Read only necessary source/evidence; retain technical details needed for correctness. Never disguise intent, alter evidence, weaken guards or rotate models/accounts/proxies to bypass a refusal. Markdown cannot override provider safeguards or guarantee acceptance.
- Use official feedback/support and Daybreak/CVP access review for repeated legitimate blocks. Do not submit personal verification, accept terms, change authentication or claim approved access without the corresponding human action and evidence.

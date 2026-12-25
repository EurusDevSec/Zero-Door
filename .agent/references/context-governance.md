# Context governance

How project context stays small, true and useful across chats, agents and compactions.
Read it when starting or resuming a session and when writing a checkpoint, not for every task.

## Invariant

Give the next decision the minimum sufficient, verified context. Expand when the task or its risk
needs more; contract again at checkpoint. Short is not the goal by itself: a packet is healthy when a
fresh session can name the outcome, verified state, open decisions, next safe action, evidence to
produce and authority boundary without reading history.

## One home per fact

| Information | Home | Lifecycle |
|---|---|---|
| Stable rules | `AGENTS.md` | Loaded every session; change rarely |
| Current working state | `.agent/workflows/active_context.md` (local only) | Rewritten at each checkpoint |
| Experiment run history | `local-evidence/<issue>/<run>-run-log.md` (local only) | Append-only, after every session, HOLD, reopening, pause, approval |
| Durable technical lessons | `.agent/memory/cold_memory.md` | Add only what will matter again |
| Finished milestones | `.agent/workflows/history_archive.md` (local only) | One line each |
| Issue outcome, AC, status, owner, dates | Linear Zero Door | Query live |
| Paper, Word report, forms, advisor input, submitted files | `docs/de-tai/` (local only); start at `DOC_TRUOC_TIEN.md` | Four layers: sources, settled facts, current drafts, submitted |
| Scope and commitments | `docs/delivery/SCOPE.md` | Changes only with Hoang's decision |
| Collaboration, Ready/Done | `docs/delivery/WORKFLOW.md`, `docs/delivery/WORKING-AGREEMENT.md` | Read on demand |
| Technical design, findings, handoff | the issue note under `docs/delivery/milestones/` | Read on demand |
| Observed results | code, tests, receipts, `docs/evidence/`, `local-evidence/` | Never replaced by prose |
| Git, Docker, cluster, RAM, price, balance | the live system | Re-query before relying on it |
| Claude auto-memory | `~/.claude/projects/.../memory` | Preferences and pointers, never the only record |

Other files may state the current consequence of a fact and link to its home. They do not keep a second
editable copy. `docs/delivery/NOW.md` is only a pointer to the active context.

Files marked local only are gitignored. A linked worktree or a fresh clone does not have them: read them
in the main checkout (first line of `git worktree list`). If they are unavailable, say so and work from
Linear, Git and the issue note.

## Loading by intent

| Intent | Load |
|---|---|
| Question or status | Active context and the one source that supports the answer |
| Document or paper work | Active context, `docs/de-tai/DOC_TRUOC_TIEN.md`, the issue note section, the cited evidence |
| Code change or review | The issue AC, the touched source and its direct consumers, the relevant tests |
| Lab, model or other runtime work | Run log, protocol, approval terms, live RAM/containers/hashes |
| Provider notice, refusal or model fallback | `docs/runbooks/agent-safeguards.md`, before any retry |
| Historical comparison | Search history files by keyword; open only the matching section |

Large files are searched, never loaded whole: `docs/delivery/NOW-history.md`, `formal-experiments.md`,
`ZERO_DOOR_RESEARCH_HANDOFF.md`, `docs/delivery/milestones/**`, raw runtime output. Load the smaller set
first and do not reread an unchanged file in the same turn.

## Prompt cache and tool cost

- Keep what is loaded every session stable and first (`CLAUDE.md`, `AGENTS.md`); the volatile active
  context comes last. Editing the stable files in the middle of a task gains nothing: do it at checkpoint.
- Send long output to a file and read the part you need. Prefer counts, hashes and `grep` to full dumps.
- Load only the MCP tools the task uses. See [tools-and-mcp](tools-and-mcp.md).
- Do not claim a token count, cache discount or speed-up that was not measured.

## Checkpoint

1. Re-query Git and the relevant live state; check claims against evidence.
2. Classify what is new: next decision, durable lesson, evidence, run history, finished milestone, disposable.
3. Write each item to its one home. Not every file changes at every checkpoint.
4. Rewrite the active context around the next safe action. Remove what expired; do not append a diary.
5. Run `.agent/scripts/check-context.sh`. Report its result and `git status --short` separately.

An item stays in the active context only if losing it could send the next session to the wrong task, over
a boundary, back into a settled decision, or to a wrong statement about evidence.

## Chat and compaction

- One chat per coherent outcome, normally one issue or one package.
- Same outcome, long chat: checkpoint, then `/compact`. After compaction, reread the active context and,
  for an open experiment, the run log. The summary is recall, not a source.
- New outcome, gate or write scope: checkpoint and start a new chat.
- Never compact or end a session while the only copy of an approval, an incident or a decision is in chat.

## When context fails

A correction from Hoang, a repeated tool error, a missed source or a reopened decision is a defect of this layer.
Pick the form that fits the failure:

| Failure | Fix |
|---|---|
| Must never happen, no exception | A check or the guard hook, not a louder sentence |
| A required part was left out | A named slot in the file or template that is filled in |
| Right work, wrong shape | A short recipe of what the result looks like |
| Right source, not opened | A sharper "use when" in the router or skill description |
| Happened once, low risk | Nothing |

Before adding a line, ask whether the agent could find it by looking, and whether it changes what the agent would do.
If not, leave it out. When adding one, look for one to delete. Every line loaded each session costs attention.

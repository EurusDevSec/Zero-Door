# Claude Code — ZERO DOOR

@AGENTS.md

`AGENTS.md` holds the shared rules for Claude and Codex. They and the active context are imported here, so do
not open them again unless they changed during the session or the chat was compacted. The import drops front matter. The safeguards runbook is not imported: see section 7 of `AGENTS.md`.

- Claude's hydration is accepted. Do not repeat it without a specific new need.
- Claude is a development collaborator. The model used inside the experiment is a separate, pinned decision.
- Project skills are listed as `zero-door-*`. Their real text is in `.agent/skills/`.
- Claude auto-memory keeps preferences and pointers. Project state goes to its home in the repository.
- After compaction, trust the active context and the run log over the chat summary.

## Compact Instructions

Keep in the summary, in this order:

1. Hoang's approvals, refusals and standing constraints, word for word, with what each one covers.
2. Open HOLDs, running processes and sealed paths, and whether a reopening was approved or only proposed.
3. Exact IDs, hashes, paths and commands of the work in progress.
4. What was verified, with the command, and what was not.
5. The one next step and who has to act.

Drop tool output, earlier drafts and steps that are already in the run log, the active context or Git.

@.agent/workflows/active_context.md

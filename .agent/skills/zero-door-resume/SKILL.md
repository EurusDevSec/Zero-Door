---
name: zero-door-resume
description: 'Use when a ZERO DOOR chat starts, continues or was just compacted: "tiếp tục", "đầu ngày", "đang tới đâu", /init, continue.'
---

# Resume

1. Have `.agent/workflows/active_context.md` in context (main checkout if this is a worktree or clone). Claude Code
   imports it in a new chat; read it again after compaction or if it changed.
2. Run `git status --short`, `git rev-parse --short HEAD` and `.agent/scripts/check-context.sh`. Live state
   overrides the file. Investigate a mismatch; never discard someone's changes to make it match.
3. If it names an open study, read the run log before saying anything about that study.
4. Load only what the request needs, using the intent table in
   [context governance](../../references/context-governance.md). Do not open history files.
5. If the active context is stale or has no safe next action, say so and repair it before risky work.
6. Tell Hoang in a few plain sentences: where the project stands, what is waiting on whom, and one next step.

Resuming grants nothing. It does not start Docker, a model call, a commit, a push or a Linear write.

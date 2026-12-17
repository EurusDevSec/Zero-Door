---
name: zero-door-checkpoint
description: 'Use when ZERO DOOR work pauses or a package is finished: "lưu lại", "cuối ngày", "tạm dừng", /save, before /compact or switching project.'
---

# Checkpoint

1. Follow the checkpoint steps in [context governance](../../references/context-governance.md).
2. Open experiment: append to its run log first (time, session, counts, capture and cleanup state, RAM; for a
   failure also the exact error, failing step, cause marked as inferred or proven, receipt hash; Hoang's words
   verbatim for any decision). Never edit an old entry.
3. Rewrite `.agent/workflows/active_context.md`: state, open decisions, one next safe action, boundaries. Keep
   it under 100 lines. A fresh chat must be able to run the next action from it: full paths, exact command, thresholds,
   and what must be on or off first. Quote an approval exactly or link to where it is recorded.
4. Durable technical lesson: add one line to `.agent/memory/cold_memory.md`. Finished milestone: one line in
   `.agent/workflows/history_archive.md`. Technical handoff: the issue note.
5. Run `.agent/scripts/check-context.sh`. Report its result, the changed files and `git status --short`.
6. If Hoang had to correct something, or the same tool error came back, fix the cause now: see "When context fails" in
   the governance file.
7. If a package is finished, offer to commit it. Do not commit, push or write to Linear without approval.

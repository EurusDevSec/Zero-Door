---
name: zero-door-publish
description: 'Use when ZERO DOOR work may leave this machine: commit, push, pull request, merge, Linear comment or status.'
---

# Publish

Commit, push, merge, Linear write and paper submission are separate approvals. One does not imply another.

1. Show the file list and what stays out. Stage exact paths; never `git add .`, `git add -A` or `git add -f`.
2. Internal or personal material stays on this machine. The list is the last section of `.gitignore`. If a file
   looks internal and is not listed, ask before staging it.
3. Search the staged diff for secrets, e-mail addresses, unblinded labels and links to local-only files.
4. One package per commit, split by issue: `type(zer-NN): what changed`. Use the real date.
   No "Generated with" line and no AI co-author line in commits, pull requests or comments.
5. Branch names start with the issue, for example `zer-33-baseline-source-ledger`. Merge with a merge commit.
6. Code issue is Done only with review, verification, merge and Hoang's acceptance. Claude never ticks an AC.
7. Read back what was published and report the link. Hoang submits papers and official forms.

---
name: zero-door-lab-run
description: 'Use when a ZERO DOOR experiment is about to run, pause, reopen or close, when it stops with a HOLD or error, or before any Docker start or paid model call: "chạy tiếp", "mở lại", "chạy tới đâu rồi".'
---

# Lab run

The protocol and the approval of the study decide; this skill only keeps the order of steps.

## Before

1. Read the run log, the protocol and the approval terms. Confirm that Hoang's approval covers this action now.
   A pause or a HOLD needs a new explicit word from Hoang.
2. Check live: package hashes and source pins, remaining sessions and budget, no unrelated running container,
   enough free RAM. Containers can start with Docker: list them after Docker is up, before a session is used.
   Do not stop a container or close a program that is not ours: ask.
3. Do not edit, test or index files in the worktree that holds the sealed source.

## During

4. One session at a time, through the study's own runner, in the background. No polling loop.
5. While the study is open, look only at counts and neutral codes. Never open results, group labels or conditions.

## After each session

6. Check capture counts, cleanup state and restored configuration. Append to the run log before the next step.
7. Clean: continue with the next session, or close the block when its positions or sessions are used up.
8. HOLD, error or unclean cleanup: stop and follow [diagnose-hold](diagnose-hold.md). Only Hoang reopens, before
   anyone has seen outcomes.

## Never

Rerun or replace a failed trial, reset a quota, change the protocol, scorer, prompt, model or guard, or score
before every block is closed. Keep every failure in the record. Stop Docker when the window ends.

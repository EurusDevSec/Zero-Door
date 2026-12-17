---
name: zero-door-verify
description: Use when about to say that ZERO DOOR code, a document, a paper number or evidence is correct or finished, or on "kiểm tra", /test, /verify.
---

# Verify

1. State the claim and the AC it serves. Choose the lowest level that proves it:
   L0 format, links, hashes, schema; L1 unit tests with fakes; L2 local lab functional check;
   L3 approved pilot or formal trial. A lower level never proves a higher claim.
2. Confirm that an "offline" test really opens no connection to the lab or a provider before running it.
3. L2 and L3 need an approved window: use the lab-run skill.
4. Evidence must be newer than the last change: rerun the full check after editing, then read its exit code and counts.
   An earlier run, a partial check or another agent's "done" does not count. Go through the AC line by line.
5. Record command, time with timezone, revision and dirty state, expected, actual and evidence path.
6. Report PASS, FAIL, PARTIAL, BLOCKED, UNKNOWN or NOT RUN. Missing data and a broken tool are not PASS.
   Keep API accepted, action completed and recovery verified as three separate facts.
7. After a failure change one thing for a stated reason, then retest. Keep the failed output. A regression test counts
   only if it was seen failing on the old code and passing on the new code.
8. Paper numbers: recompute from the closed dataset with the script kept next to the paper source. Keep studies
   in separate tables and label extra analysis as post hoc.

# Diagnose a HOLD or a failed run

Read this when a session stops, cleanup is unclean, or the same error returns. Everything here is read-only until Hoang
decides. The goal is one cause backed by evidence, not a quick patch.

1. **Save first.** Copy logs that the next start would overwrite, and the receipt hash, into `local-evidence`, outside
   the study folder. Done when a restart can no longer destroy the evidence.
2. **Read the exact error** and find the first failing boundary: wrapper, Docker, cluster API, agent, provider, fixture,
   scorer or cleanup. Compare what went in and what came out there. Keep outcomes and labels closed.
3. **Compare with a run that worked.** List every difference in time, RAM, order and state, even small ones.
4. **Write one hypothesis:** "X caused it because Y." Find an observation that would prove it wrong, and check it.
   Mark the result PROVEN, INFERRED or UNKNOWN. Only a reproduced cause is PROVEN.
5. **Reproduce on a copy** or with a fake, never on the sealed study. A fix needs a test that fails on the old code.
6. **Report:** exact error, failing step, cause with its mark, what was lost, what stays valid, the way forward, and
   what Hoang has to decide. Add the same facts to the run log.

Third failure with the same cause: stop patching. Question the design or the environment with Hoang.

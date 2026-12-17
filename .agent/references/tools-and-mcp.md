# Tools and MCP

Open this when a task needs one of these tools. It is not session-start reading.

## Shell and Python

- Hoang uses Bash (Git Bash). Scripts and instructions are `.sh`; details in
  [bash-tooling](../../docs/runbooks/bash-tooling.md).
- The Windows console is not UTF-8: set `PYTHONUTF8=1` for Python that prints Vietnamese.
- Set `MSYS_NO_PATHCONV=1` when a container path such as `/var/...` is an argument.
- Every `kubectl` or `helm` command names `--context k3d-zero-door`.

## Linear

- The workspace is `linear.app/zero-door`, team `ZER`, project `P-ZER-1`. IDs and mapping:
  [linear/README](../../docs/delivery/linear/README.md).
- Codex uses its connection `linear_zero_door`. Claude uses the Linear connector of its own session.
  Either way, check that a returned URL belongs to `linear.app/zero-door/` before writing.
- Do not add a duplicate server or re-authenticate on a routine visit. Missing tools in a running session
  means reload the tools first.
- Read only the issue in hand. Writing a comment, status or field needs Hoang's approval for that content.

## GitNexus

- Alias `zero_door`, local index `.gitnexus/` (gitignored). Check freshness at
  `gitnexus://repo/zero_door/context` before trusting the graph.
- `query` finds execution flows, `context` explains one symbol, `impact` shows what a change reaches.
  CLI: `gitnexus query "<concept>" -r zero_door --limit 3`,
  `gitnexus context "<symbol>" -r zero_door --file <path> --limit 5`.
- Refresh after code changes with `gitnexus analyze`. Do not enable embeddings, generate a wiki or publish an index.
- Use `rg` and direct reads for prose, manifests and dynamic Kafka/HTTP links. The graph is a map, not runtime proof.

## Docker and the lab

- Docker stays off unless an approved window needs it. Start only what that window uses.
- Resource profile and limits: [local-resources](../../docs/runbooks/local-resources.md).

## Output discipline

- Cap unknown output by bytes, not lines: `cmd 2>&1 | head -c 4000`, or `tail -c 4000` for logs and test failures. One long
  line can still flood the context after `head -n`.
- Filter before printing: `--short`, `--stat`, `wc -l`, `grep -c`.
- Runtime logs go to files. Read the failing part and the receipt, not the whole log.
- Never print a secret, an unblinded label or a result of an open study.

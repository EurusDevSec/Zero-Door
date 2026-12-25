#!/usr/bin/env bash
# Check that the agent layer is complete, small and correctly linked. Read-only.
# Usage: .agent/scripts/check-context.sh [repo_root]
# Prints CONTEXT_CHECK=PASS (exit 0) or ERROR= lines and CONTEXT_CHECK=FAIL (exit 1). Warnings do not fail.
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="${1:-$(cd "$script_dir/../.." && pwd)}"
cd "$root"
context=.agent/workflows/active_context.md
errors=0
error() { echo "ERROR=$*"; errors=$((errors + 1)); }
warn() { echo "WARNING=$*"; }

if [[ ! -f "$context" ]]; then
    echo "ERROR=$context is missing. It is local only: use the main checkout (first line of 'git worktree list')."
    echo "CONTEXT_CHECK=FAIL"
    exit 1
fi

# 1. Front matter keys and pointers.
front="$(tr -d '\r' < "$context" | awk 'NR==1 && $0!="---" {exit} NR>1 && $0=="---" {exit} NR>1')"
for key in project status active_milestone active_issue active_note run_log authority last_reviewed; do
    value="$(sed -n "s/^${key}:[[:space:]]*//p" <<< "$front" | head -n 1)"
    if [[ -z "$value" ]]; then
        error "missing front matter key: $key"
    elif [[ "$key" == active_note || "$key" == run_log ]] && [[ "$value" != none && ! -f "$value" ]]; then
        error "$key target does not exist: $value"
    elif [[ "$key" == run_log && "$value" != none ]] && (( $(grep -cF -- "$value" "$context") < 2 )); then
        error "run_log path must also appear in the body: Claude's import drops the front matter"
    fi
done
if grep -Eq '^git_(head|state):' <<< "$front"; then
    error "Git state must be queried live, not stored in the active context"
fi

# 2. Required sections.
for heading in "## Current verified state" "## Open decisions and blockers" "## Next safe action" \
    "## Boundaries" "## Context expansion" "## Checkpoint rule"; do
    grep -qF -- "$heading" "$context" || error "missing section: $heading"
done

# 3. Size of what every session loads. Limits trigger a review; they do not prove bad content.
limit() {
    local size
    size="$(wc -c < "$1")"
    echo "SIZE $1 $size"
    (( size <= $2 )) || warn "$1 is $size bytes (review above $2)"
}
limit "$context" 9000
limit AGENTS.md 9000
limit CLAUDE.md 2500
if grep -q '^@docs/runbooks/agent-safeguards.md' CLAUDE.md; then
    warn "CLAUDE.md imports the 15 KB safeguards runbook again; section 7 of AGENTS.md is the always-loaded part"
fi
grep -qF 'docs/runbooks/agent-safeguards.md' AGENTS.md || error "AGENTS.md no longer points to the safeguards runbook"
[[ ! -f docs/delivery/NOW.md ]] || limit docs/delivery/NOW.md 2000
lines="$(wc -l < "$context")"
(( lines <= 100 )) || warn "$context has $lines lines; look for history that belongs elsewhere"

# 4. Local links in the agent layer. One grep for all files: forks are slow in Git Bash.
mapfile -t docs < <(find .agent -name '*.md' -not -path '.agent/workflows/archive/*')
docs+=(AGENTS.md CLAUDE.md)
[[ ! -f docs/delivery/NOW.md ]] || docs+=(docs/delivery/NOW.md)
while IFS= read -r hit; do
    hit="${hit%$'\r'}"
    file="${hit%%:](*}"
    target="${hit#*:](}"
    target="${target%)}"
    target="${target%%#*}"
    case "$target" in ''|http://*|https://*) continue ;; esac
    dir="."
    [[ "$file" != */* ]] || dir="${file%/*}"
    [[ -e "$dir/$target" ]] || error "broken link in $file: $target"
done < <(grep -oHE '\]\([^)[:space:]]+\)' "${docs[@]}" || true)

# 5. Every skill says when to use it, has a Claude entry with the same header, and a route in AGENTS.md.
header() { awk '{sub(/\r$/, "")} /^---$/ {n++; next} n==1' "$1"; }
for skill in .agent/skills/*/SKILL.md; do
    name="${skill%/SKILL.md}"
    name="${name##*/}"
    head="$(header "$skill")"
    [[ $'\n'"$head"$'\n' == *$'\n'"name: $name"$'\n'* ]] || error "skill name differs from its folder: $name"
    [[ "$head" =~ description:\ \'?Use\ when ]] || error "skill description must start with 'Use when': $name"
    (( ${#head} <= 400 )) || warn "skill header of $name has ${#head} characters; it is loaded every session"
    grep -qF "$skill" AGENTS.md || error "skill is not routed in AGENTS.md: $name"
    entry=".claude/skills/$name/SKILL.md"
    if [[ ! -f "$entry" ]]; then
        error "missing Claude entry: $entry"
    elif [[ "$head" != "$(header "$entry")" ]]; then
        error "Claude entry header differs: $entry"
    fi
done

# 6. Internal files must stay out of Git.
internal=("$context" .agent/workflows/history_archive.md docs/delivery/NOW.md docs/delivery/NOW-history.md
    docs/delivery/WORKING-AGREEMENT.md docs/runbooks/agent-safeguards.md local-evidence/x learning/x docs/de-tai/x)
ignored="$(git check-ignore --no-index "${internal[@]}" || true)"
for path in "${internal[@]}"; do
    [[ $'\n'"$ignored"$'\n' == *$'\n'"$path"$'\n'* ]] || error "internal path is not ignored by Git: $path"
done
tracked="$(git ls-files -- "${internal[@]}")"
[[ -z "$tracked" ]] || error "internal path is tracked by Git: ${tracked//$'\n'/ }"

# 7. The guard still blocks what it should.
if command -v node > /dev/null; then
    node .agent/hooks/guard.test.cjs > /dev/null 2>&1 || error "guard test failed: node .agent/hooks/guard.test.cjs"
fi
grep -qsF '.agent/hooks/guard.cjs' .claude/settings.json || warn "guard hook is not enabled in .claude/settings.json"

if (( errors > 0 )); then
    echo "CONTEXT_CHECK=FAIL"
    exit 1
fi
echo "CONTEXT_CHECK=PASS"

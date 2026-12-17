// Run: node .agent/hooks/guard.test.cjs
'use strict';
const assert = require('assert');
const path = require('path');
const { spawnSync } = require('child_process');
const { check } = require('./guard.cjs');

const cmd = c => (check({ tool_input: { command: c } }, []) || {}).decision || 'none';
const cases = {
  deny: [
    'git add -f docs/delivery/NOW.md', 'git add .', 'git add -A', 'cd x && git add --all', 'git -C ../repo add -Af',
    'git push --force origin main', 'git push -f', 'git push origin +main', 'git push --force-with-lease',
    'git reset --hard HEAD~1', 'git clean -fd', 'git checkout -- .', 'git restore .',
    'docker system prune -af', 'docker volume prune', 'docker rm -f k3d-zero-door-server-0', 'k3d cluster delete zero-door',
    'git status; git add .', 'GIT_PAGER=cat git add .',
    'git commit -m "x\n\nCo-Authored-By: Claude <a@b>"',
    "git commit -F - <<'M'\nfix\n\nCo-Authored-By: Claude Opus <x>\nM",
    'gh pr create --body "Generated with [Claude Code](https://x)"',
  ],
  ask: ['codex exec "review"', 'cd wt && codex exec -m x'],
  none: [
    'git add .agent/README.md .gitignore', 'git add ./docs/a.md', 'git status --short', 'git push -u origin feat', 'git reset HEAD a.md',
    'git commit -m "docs(zer-59): add run log"', 'git checkout -- a.md', 'git log --grep "Generated with Claude"',
    'git commit -m "explain why git add . is blocked"', 'echo "git add -f is blocked"', 'rg "docker system prune" docs',
    "cat > a.md <<'E'\ngit add .\ndocker system prune\nE", 'docker ps -a', 'gh pr view 1 --json body | grep -c "generated with claude"', 'docker stop k3d-zero-door-server-0', 'codex --version',
  ],
};
let n = 0;
for (const [want, list] of Object.entries(cases)) for (const c of list) { assert.strictEqual(cmd(c), want, c); n++; }

const sealed = ['C:/Work/wt/', 'R:/p/local-evidence/ro60'];
const file = f => (check({ tool_input: { file_path: f } }, sealed) || {}).decision || 'none';
for (const [f, want] of [
  ['C:\\Work\\wt\\a.py', 'deny'], ['/c/work/wt/sub/a.py', 'deny'], ['C:/Work/x/../wt/a.py', 'deny'], ['R:/p/local-evidence/ro60/s.json', 'deny'],
  ['R:/p/local-evidence/ro60-run-log.md', 'none'], ['C:/Work/wt2/a.py', 'none'],
]) { assert.strictEqual(file(f), want, f); n++; }

const shell = c => (check({ cwd: 'R:\\p', tool_input: { command: c } }, [...sealed, 'R:/p/scratch/zer52-checkout']) || {}).decision || 'none';
for (const [c, want] of [
  ['rm -rf scratch/zer52-checkout', 'deny'], ['rm -rf /r/p/scratch', 'deny'], ['rm -rf scratch/*', 'deny'], ['rm scratch/zer5*', 'deny'],
  ['rm local-evidence/ro60/s.json', 'deny'], ['git worktree remove --force scratch/zer52-checkout', 'deny'], ['mv scratch/zer52-checkout /c/old', 'deny'],
  ['Remove-Item -Recurse -Force "R:\\p\\scratch\\zer52-checkout"', 'deny'], ['mv a.txt local-evidence/ro60/', 'deny'], ['cd x && rm -r C:/Work/wt', 'deny'],
  ['rm *.log', 'none'], ['rm scratch/a.txt', 'none'], ['mv a.txt scratch', 'none'], ['git worktree remove scratch/zer25-checkout', 'none'],
  ['git worktree list', 'none'], ['rm -rf scratch/zer52-checkout-old', 'none'], ['cat local-evidence/ro60/s.json', 'none'],
]) { assert.strictEqual(shell(c), want, c); n++; }

const run = input => spawnSync(process.execPath, [path.join(__dirname, 'guard.cjs')], { input, encoding: 'utf8' });
const blocked = run(JSON.stringify({ tool_name: 'Bash', tool_input: { command: 'git add .' } }));
assert.strictEqual(JSON.parse(blocked.stdout).hookSpecificOutput.permissionDecision, 'deny');
const quiet = run(JSON.stringify({ tool_name: 'Bash', tool_input: { command: 'ls' } }));
assert.deepStrictEqual([quiet.status, quiet.stdout], [0, '']);
n += 2;
console.log('GUARD_TEST=PASS cases=' + n);

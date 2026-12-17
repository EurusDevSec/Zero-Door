// PreToolUse guard for rules that have no exception. It catches mistakes, not deliberate evasion.
// Claude Code sends the tool call as JSON on stdin. No output means "no opinion".
'use strict';
const fs = require('fs');
const path = require('path');

const SEALED_MESSAGE = 'Sealed while the study is open: ';
const SEALED_LIST = path.join(__dirname, '..', 'workflows', 'sealed-paths.txt');
const AI_CREDIT = /co-authored-by:.*(claude|anthropic|codex|openai)|generated (with|by)\W{0,3}(claude|codex)/i;

// Split a shell command into simple commands. Heredoc bodies are text, not commands.
function commands(text) {
  const body = text.replace(/<<-?\s*(['"]?)(\w+)\1([^\n]*)\n[\s\S]*?\n[ \t]*\2(?=\s|$)/g, '$3');
  const out = [[]];
  let word = null, quote = null;
  const endWord = () => { if (word !== null) { out[out.length - 1].push(word); word = null; } };
  for (let i = 0; i < body.length; i++) {
    const c = body[i];
    if (quote) {
      if (c === quote) quote = null; else word += c;
    } else if (c === '"' || c === "'") {
      quote = c; if (word === null) word = '';
    } else if (/[;&|()\n]/.test(c)) {
      endWord(); out.push([]);
    } else if (/\s/.test(c)) {
      endWord();
    } else {
      word = (word === null ? '' : word) + c;
    }
  }
  endWord();
  return out.map(w => { while (w.length && /^\w+=/.test(w[0])) w.shift(); return w; }).filter(w => w.length);
}

const shortFlag = (args, letter) => args.some(a => /^-[a-zA-Z]+$/.test(a) && a.includes(letter));

function git(words) {
  let i = 1;
  while (i < words.length && words[i].startsWith('-')) i += /^(-C|-c|--git-dir|--work-tree)$/.test(words[i]) ? 2 : 1;
  const sub = words[i], args = words.slice(i + 1);
  if (sub === 'add') {
    if (args.includes('--force') || shortFlag(args, 'f')) return 'git add -f can publish an internal file. Stage exact paths without -f.';
    if (args.some(a => /^(\.|\.\/|--all|\*)$/.test(a)) || shortFlag(args, 'A')) return 'git add of everything is not allowed here. Stage exact paths.';
  }
  if (sub === 'push' && (args.some(a => /^--force/.test(a) || /^\+/.test(a)) || shortFlag(args, 'f'))) return 'Force push is not allowed.';
  if (sub === 'reset' && args.includes('--hard')) return 'git reset --hard discards uncommitted work. Use a reversible way.';
  if (sub === 'clean' && (args.includes('--force') || shortFlag(args, 'f'))) return 'git clean deletes local-only files.';
  if ((sub === 'checkout' || sub === 'restore') && args.some(a => a === '.' || a === './')) return 'This discards all uncommitted work. Name the exact files.';
  return null;
}

function docker(words) {
  const args = words.slice(1), text = args.join(' ');
  if (/^(system|volume|container|image|builder) prune/.test(text)) return 'docker prune can delete the lab. Remove one named item instead.';
  if (/^(rm|container rm|volume rm|network rm)\b/.test(text) && text.includes('k3d-zero-door')) return 'This deletes part of the ZERO DOOR lab.';
  return null;
}

// Deleting or moving a sealed path, something inside it, or a folder that contains it.
const REMOVERS = /^(rm|rmdir|rd|ri|del|erase|unlink|remove-item|mv|move|mi|move-item|rename-item|ren)$/i;
function removesSealed(words, name, sealed, cwd) {
  let args = words.slice(1);
  if (name === 'git') {
    const at = words.indexOf('worktree');
    if (at < 0 || !/^(remove|move)$/.test(words[at + 1] || '')) return null;
    args = words.slice(at + 2);
  } else if (!REMOVERS.test(name)) return null;
  args = args.filter(a => !/^-/.test(a));
  const moves = /^(mv|move|mi|move-item)$/i.test(name);
  for (const [i, arg] of args.entries()) {
    const target = normal(path.win32.resolve(cwd, normal(arg))).replace(/\/$/, '');
    const glob = new RegExp('^' + target.replace(/[.+^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '[^/]*').replace(/\?/g, '[^/]') + '$');
    const destination = moves && i > 0 && i === args.length - 1;
    for (const p of sealed.map(s => normal(s).replace(/\/$/, ''))) {
      const parents = p.split('/').map((_, n, all) => all.slice(0, n + 1).join('/'));
      if ((target + '/').startsWith(p + '/') || (!destination && parents.some(x => glob.test(x)))) return SEALED_MESSAGE + p + '. Only Hoang can unseal it.';
    }
  }
  return null;
}

function checkCommand(text, sealed, cwd) {
  let ask = null;
  for (const words of commands(text)) {
    const name = path.basename(words[0].replace(/\\/g, '/')).replace(/\.exe$/i, '');
    let reason = null;
    if (name === 'git') reason = git(words);
    else if (name === 'docker') reason = docker(words);
    else if (name === 'k3d' && words[1] === 'cluster' && words[2] === 'delete') reason = 'This deletes the lab cluster.';
    else if (name === 'codex' && words[1] === 'exec') ask = 'Codex CLI: chỉ chạy khi Hoàng yêu cầu. Bình thường chỉ viết file prompt cho astra.';
    reason = reason || removesSealed(words, name, sealed, cwd);
    if (reason) return { decision: 'deny', reason };
    const publishes = (name === 'git' && words.includes('commit')) || (name === 'gh' && /^(pr|issue)$/.test(words[1] || '') && !/^(view|list|status|checks|diff)$/.test(words[2] || ''));
    if (publishes && AI_CREDIT.test(text)) return { decision: 'deny', reason: 'No AI attribution line in commits, pull requests or comments.' };
  }
  return ask ? { decision: 'ask', reason: ask } : null;
}

const normal = p => path.win32.normalize(p.replace(/^\/([a-zA-Z])\//, '$1:/')).replace(/\\/g, '/').toLowerCase();

function checkFile(file, sealed) {
  const target = normal(file);
  const hit = sealed.map(normal).find(p => target === p || target.startsWith(p.replace(/\/?$/, '/')));
  return hit ? { decision: 'deny', reason: SEALED_MESSAGE + hit + '. Only Hoang can unseal it.' } : null;
}

function readSealed() {
  try {
    return fs.readFileSync(SEALED_LIST, 'utf8').split(/\r?\n/).map(l => l.trim()).filter(l => l && !l.startsWith('#'));
  } catch { return []; }
}

function check(call, sealed = readSealed()) {
  const input = call.tool_input || {};
  if (typeof input.command === 'string') return checkCommand(input.command, sealed, call.cwd || process.cwd());
  const file = input.file_path || input.notebook_path;
  return typeof file === 'string' ? checkFile(file, sealed) : null;
}

module.exports = { check, commands };

if (require.main === module) {
  const result = check(JSON.parse(fs.readFileSync(0, 'utf8')));
  if (result) {
    process.stdout.write(JSON.stringify({ hookSpecificOutput: {
      hookEventName: 'PreToolUse', permissionDecision: result.decision, permissionDecisionReason: result.reason } }));
  }
}

#!/usr/bin/env node
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { homedir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const CLIENTS = ['claude-code', 'codex', 'opencode'];
const ARCHIVE = 'https://github.com/BRYANN2K/stip/tree/stip-2';
const STIP2 = ['stip-bootstrap', 'stip-explore', 'stip-validate', 'stip-apply', 'stip-check', 'stip-docs', 'stip-archive'];
const HELP = `Stip installer: [--agent claude-code codex opencode] [--global] [--yes] [--dry-run]
Installs two skills, stip-define and stip-build. Default: Claude Code, in this project; --global installs them for all your projects.
The seven skills of Stip 2 are archived: ${ARCHIVE}`;

function fail(message) { console.error(message); process.exit(1); }
function run(cmd, argv) {
  const result = spawnSync(cmd, argv, { stdio: 'inherit', shell: false });
  if (result.error) fail(`${cmd}: ${result.error.message}`);
  if (result.status !== 0) process.exit(result.status || 1);
}

const args = process.argv.slice(2);
const agents = [];
let global = false, yes = false, dry = false;
for (let i = 0; i < args.length; i++) {
  const arg = args[i];
  if (arg === '--global' || arg === '-g') global = true;
  else if (arg === '--yes' || arg === '-y') yes = true;
  else if (arg === '--dry-run') dry = true;
  else if (arg === '--preview') continue; // Stip 3 was optional until December 2026: the command of that time still works.
  else if (arg === '--agent' || arg === '-a') {
    const before = agents.length;
    while (i + 1 < args.length && !args[i + 1].startsWith('-')) {
      const name = args[++i];
      if (!CLIENTS.includes(name)) fail(`Unsupported agent: ${name}. Choose among ${CLIENTS.join(', ')}.`);
      agents.push(name);
    }
    if (agents.length === before) fail('--agent requires at least one client ID');
  } else if (arg === '--help' || arg === '-h') { console.log(HELP); process.exit(0); }
  else if (arg === '--opencode-plugin' || arg === '--no-opencode-plugin') fail(`${arg} belongs to Stip 2, which is archived: ${ARCHIVE}`);
  else fail(`Unknown option: ${arg}`);
}
const selected = agents.length ? [...new Set(agents)] : ['claude-code'];
const skills = JSON.parse(readFileSync(join(root, 'skill-registry.json'), 'utf8')).skills.map(s => s.name);
// The seven skills of Stip 2 stay where they are. Name the ones found, because they get no more updates.
const base = global ? homedir() : process.cwd();
const folders = ['.agents/skills', '.claude/skills', '.codex/skills', '.opencode/skills', '.config/opencode/skills'];
const stip2 = STIP2.filter(name => folders.some(folder => existsSync(join(base, folder, name))));

// The engine needs Python: check it before anything is written.
run('python3', ['-c', 'import sys; sys.exit(None if sys.version_info >= (3, 10) else "Stip needs Python 3.10 or later")']);
if (dry) {
  console.log(JSON.stringify({ agents: selected, scope: global ? 'global' : 'project', skills, stip2 }, null, 2));
  process.exit(0);
}
// Copy the skills, so that they do not depend on npm's temporary cache.
const add = ['--yes', '--package=skills@1.5.25', 'skills', 'add', root, '--skill', ...skills, '--agent', ...selected, '--copy'];
if (global) add.push('--global');
if (yes) add.push('--yes');
run('npx', add);
console.log(`Stip is installed: ${skills.join(' and ')}. Bring an idea to your coding client: /stip-define I want to ... ($stip-define in Codex).`);
if (stip2.length) {
  console.log(`\nStip 2 is still installed here (${stip2.join(', ')}). It is archived and gets no more updates: ${ARCHIVE}\n`
    + `Keep it until your changes in .workflow/ are closed, then remove it: npx skills remove ${stip2.join(' ')}${global ? ' --global' : ''}`);
}

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { delimiter, dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const launcher = join(root, 'bin', 'install.mjs');
const SKILLS = ['stip-define', 'stip-build'];

// A fake `npx` records its arguments, so nothing real is installed.
function fixture(t) {
  const base = realpathSync(mkdtempSync(join(tmpdir(), 'stip-launcher-')));
  t.after(() => rmSync(base, { recursive: true, force: true }));
  const bin = join(base, 'bin'), project = join(base, 'project'), home = join(base, 'home'), record = join(base, 'npx.argv');
  for (const folder of [bin, project, home]) mkdirSync(folder);
  const fake = (name, script) => { writeFileSync(join(bin, name), `#!/bin/sh\n${script}\n`); chmodSync(join(bin, name), 0o755); };
  fake('npx', `printf '%s\\n' "$@" > "${record}"`);
  const run = (...args) => spawnSync(process.execPath, [launcher, ...args], {
    cwd: project, encoding: 'utf8', env: { ...process.env, HOME: home, PATH: `${bin}${delimiter}${process.env.PATH}` },
  });
  const argv = () => existsSync(record) ? readFileSync(record, 'utf8').trim().split('\n') : null;
  return { project, home, fake, run, argv };
}

test('by default it installs the two skills for Claude Code, in the project', t => {
  const { run, argv } = fixture(t);
  const result = run();
  assert.equal(result.status, 0, result.stderr);
  assert.deepEqual(argv(), ['--yes', '--package=skills@1.5.25', 'skills', 'add', root, '--skill', ...SKILLS, '--agent', 'claude-code', '--copy']);
  assert.match(result.stdout, /\/stip-define/);
  assert.doesNotMatch(result.stdout, /Stip 2/);
});

test('it takes several clients, the global scope and an unattended run', t => {
  const { run, argv } = fixture(t);
  const result = run('--agent', 'codex', 'opencode', 'codex', '--global', '--yes');
  assert.equal(result.status, 0, result.stderr);
  assert.deepEqual(argv().slice(argv().indexOf('--agent')), ['--agent', 'codex', 'opencode', '--copy', '--global', '--yes']);
});

test('--preview, from the time Stip 3 was optional, changes nothing', t => {
  const { run, argv } = fixture(t);
  run('--agent', 'claude-code');
  const without = argv();
  const result = run('--agent', 'claude-code', '--preview');
  assert.equal(result.status, 0, result.stderr);
  assert.deepEqual(argv(), without);
});

test('--dry-run says what it would do and does nothing', t => {
  const { project, run, argv } = fixture(t);
  const result = run('--dry-run', '--agent', 'claude-code', 'codex');
  assert.equal(result.status, 0, result.stderr);
  assert.deepEqual(JSON.parse(result.stdout), { agents: ['claude-code', 'codex'], scope: 'project', skills: SKILLS, stip2: [] });
  assert.equal(argv(), null);
  assert.deepEqual(readdirSync(project), []);
});

test('a wrong option stops before anything is installed', t => {
  const { run, argv } = fixture(t);
  for (const [args, message] of [
    [['--agent', 'unknown'], /Unsupported agent: unknown/],
    [['--agent'], /at least one client/],
    [['--no-such-option'], /Unknown option/],
    [['--no-opencode-plugin'], /belongs to Stip 2, which is archived: https:\/\/github\.com\/BRYANN2K\/stip\/tree\/stip-2/],
  ]) {
    const result = run(...args);
    assert.equal(result.status, 1, args.join(' '));
    assert.match(result.stderr, message);
  }
  assert.equal(argv(), null);
});

test('without a recent Python it stops before anything is installed', t => {
  const { fake, run, argv } = fixture(t);
  fake('python3', 'echo "Stip needs Python 3.10 or later" >&2; exit 1');
  const result = run();
  assert.equal(result.status, 1);
  assert.match(result.stderr, /Python 3\.10/);
  assert.equal(argv(), null);
});

test('it names the skills of Stip 2 it finds, in the scope it installs to, and leaves them alone', t => {
  const { project, home, run } = fixture(t);
  mkdirSync(join(project, '.claude/skills/stip-apply'), { recursive: true });
  mkdirSync(join(home, '.agents/skills/stip-check'), { recursive: true });
  const local = run(), everywhere = run('--global');
  assert.match(local.stdout, /Stip 2 is still installed here \(stip-apply\)/);
  assert.match(local.stdout, /npx skills remove stip-apply$/m);
  assert.match(everywhere.stdout, /Stip 2 is still installed here \(stip-check\)/);
  assert.match(everywhere.stdout, /npx skills remove stip-check --global$/m);
  assert.ok(existsSync(join(project, '.claude/skills/stip-apply')) && existsSync(join(home, '.agents/skills/stip-check')));
});

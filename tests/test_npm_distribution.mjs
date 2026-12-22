import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, mkdirSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..');

test('the npm distribution holds the installer and both skills, without bytecode or dependencies', t => {
  const temporary = mkdtempSync(join(tmpdir(), 'stip-npm-distribution-'));
  t.after(() => rmSync(temporary, { recursive: true, force: true }));
  const distribution = join(temporary, 'distribution');
  const write = (path, content = 'fixture\n') => {
    mkdirSync(dirname(join(distribution, path)), { recursive: true });
    writeFileSync(join(distribution, path), content);
  };
  // Exercise the actual published allowlist, not a separate approximation of it.
  write('package.json', readFileSync(join(ROOT, 'package.json')));
  for (const directory of ['scripts', 'skills']) {
    write(`${directory}/.npmignore`, readFileSync(join(ROOT, directory, '.npmignore')));
  }
  const required = [
    'bin/install.mjs', 'skill-registry.json', 'scripts/stip.py', 'scripts/stip_tui.py', 'scripts/install.py',
    ...['stip-define', 'stip-build'].flatMap(name => ['SKILL.md', 'scripts/stip.py', 'scripts/stip_tui.py'].map(file => `skills/${name}/${file}`)),
    'skills/stip-define/assets/PRODUCT.md',
  ];
  for (const path of required) write(path);
  const excluded = [
    'scripts/__pycache__/stip.cpython-314.pyc', 'scripts/stip.pyc',
    'skills/stip-build/scripts/__pycache__/stip.cpython-314.pyc', 'skills/stip-build/scripts/stip.pyo',
    'skills/stip-define/node_modules/unwanted/index.js', 'packages/cockpit/go.mod', 'tests/test_install.py',
  ];
  for (const path of excluded) write(path);
  const result = spawnSync(process.platform === 'win32' ? 'npm.cmd' : 'npm', ['pack', '--dry-run', '--json', '--ignore-scripts', '--offline', '--cache', join(temporary, 'npm-cache')], { cwd: distribution, encoding: 'utf8', shell: false });
  assert.equal(result.status, 0, result.stderr);
  const files = new Set(JSON.parse(result.stdout)[0].files.map(file => file.path));
  for (const path of required) assert.ok(files.has(path), `Required distribution file missing: ${path}`);
  for (const path of excluded) assert.ok(!files.has(path), `Unwanted file in the distribution: ${path}`);
  assert.ok([...files].every(path => !path.includes('/node_modules/') && !path.includes('/__pycache__/')));
});

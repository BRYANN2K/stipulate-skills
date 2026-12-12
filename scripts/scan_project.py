#!/usr/bin/env python3
"""Describe a project from read-only, deterministic facts before onboarding.

stip-bootstrap runs this first so the agent starts from observed facts. The
scan never runs project commands, writes files, uses the network or reads the
contents of .env* files. Detection is heuristic: confirm findings in the code.
Output uses paths relative to the root only, and counts instead of identities.
"""
import argparse
from datetime import datetime, timezone
from fnmatch import fnmatchcase, translate
import json
import os
from pathlib import Path
import posixpath
import re
import subprocess
import sys
from urllib.parse import unquote

try:
    import tomllib
except ImportError:  # Python 3.10: fall back to light_toml().
    tomllib = None

SCHEMA_VERSION = 1
MAX_FILES = 20000
MAX_DRIFT = 200
MAX_ITEMS = 200          # Upper bound for every other reported list.
MAX_READ = 1 << 20       # Larger files are not parsed.
TOP_LANGUAGES = 15
EXCLUDED_DIRS = frozenset({'.git', 'node_modules', 'vendor', '.venv', 'venv', 'dist',
                           'build', 'target', '.next', '__pycache__'})
# Optional locks off: `git status` must not refresh the index (read-only scan).
# fsmonitor off: a repository config must not make the scan run a program.
GIT = ('git', '--no-pager', '--literal-pathspecs', '-c', 'core.fsmonitor=false',
       '-c', 'core.quotepath=false', '-c', 'log.showSignature=false')
GIT_ENV = {'GIT_OPTIONAL_LOCKS': '0', 'GIT_TERMINAL_PROMPT': '0', 'LC_ALL': 'C'}

LANGUAGES = {
    '.py': 'Python', '.pyi': 'Python', '.ipynb': 'Jupyter Notebook',
    '.js': 'JavaScript', '.mjs': 'JavaScript', '.cjs': 'JavaScript', '.jsx': 'JavaScript',
    '.ts': 'TypeScript', '.mts': 'TypeScript', '.cts': 'TypeScript', '.tsx': 'TypeScript',
    '.go': 'Go', '.rs': 'Rust', '.rb': 'Ruby', '.php': 'PHP', '.java': 'Java',
    '.kt': 'Kotlin', '.kts': 'Kotlin', '.scala': 'Scala', '.groovy': 'Groovy', '.gradle': 'Groovy',
    '.swift': 'Swift', '.m': 'Objective-C', '.mm': 'Objective-C', '.c': 'C', '.h': 'C',
    '.cc': 'C++', '.cpp': 'C++', '.cxx': 'C++', '.hpp': 'C++', '.hh': 'C++',
    '.cs': 'C#', '.fs': 'F#', '.vb': 'Visual Basic', '.dart': 'Dart',
    '.ex': 'Elixir', '.exs': 'Elixir', '.erl': 'Erlang', '.hs': 'Haskell',
    '.clj': 'Clojure', '.cljs': 'Clojure', '.ml': 'OCaml', '.mli': 'OCaml', '.lua': 'Lua',
    '.r': 'R', '.jl': 'Julia', '.pl': 'Perl', '.zig': 'Zig', '.nim': 'Nim', '.sol': 'Solidity',
    '.sh': 'Shell', '.bash': 'Shell', '.zsh': 'Shell', '.fish': 'Shell', '.bats': 'Shell',
    '.ps1': 'PowerShell', '.sql': 'SQL', '.html': 'HTML', '.htm': 'HTML', '.css': 'CSS',
    '.scss': 'SCSS', '.sass': 'SCSS', '.less': 'Less', '.vue': 'Vue', '.svelte': 'Svelte',
    '.astro': 'Astro', '.tf': 'HCL', '.hcl': 'HCL', '.proto': 'Protocol Buffers',
    '.graphql': 'GraphQL', '.gql': 'GraphQL', '.md': 'Markdown', '.markdown': 'Markdown',
    '.mdx': 'Markdown', '.rst': 'reStructuredText', '.json': 'JSON', '.jsonc': 'JSON',
    '.yaml': 'YAML', '.yml': 'YAML', '.toml': 'TOML', '.xml': 'XML',
}
NAMED_LANGUAGES = {'Dockerfile': 'Dockerfile', 'Makefile': 'Makefile', 'makefile': 'Makefile',
                   'GNUmakefile': 'Makefile'}
NOT_CODE = {'Markdown', 'reStructuredText', 'JSON', 'YAML', 'TOML', 'XML', 'HTML', 'CSS',
            'SCSS', 'Less', 'SQL', 'HCL', 'Protocol Buffers', 'GraphQL', 'Jupyter Notebook'}
CODE_EXTS = frozenset(ext for ext, language in LANGUAGES.items() if language not in NOT_CODE)
PATH_EXTS = frozenset(LANGUAGES) | {'.txt', '.ini', '.cfg', '.conf', '.lock', '.csv', '.svg',
                                    '.png', '.jpg', '.jpeg', '.gif', '.webp', '.pdf', '.env'}

KINDS = ('test', 'build', 'lint', 'dev', 'start')
KIND_NAMES = {
    'test': {'test', 'tests', 'check', 'unit', 'e2e', 'integration', 'coverage', 'spec'},
    'build': {'build', 'compile', 'bundle', 'dist', 'all', 'package'},
    'lint': {'lint', 'typecheck', 'type-check', 'types', 'format', 'fmt', 'style', 'tsc'},
    'dev': {'dev', 'develop', 'watch', 'serve'},
    'start': {'start', 'run', 'preview'},
}
FRAMEWORKS = {
    'node': {'next': 'next', 'react': 'react', 'vue': 'vue', 'nuxt': 'nuxt', 'svelte': 'svelte',
             '@sveltejs/kit': 'sveltekit', 'astro': 'astro', 'express': 'express',
             'fastify': 'fastify', '@nestjs/core': 'nestjs', '@angular/core': 'angular',
             'electron': 'electron', 'expo': 'expo', 'react-native': 'react-native',
             '@tauri-apps/api': 'tauri', '@tauri-apps/cli': 'tauri'},
    'python': {'fastapi': 'fastapi', 'django': 'django', 'flask': 'flask'},
    'ruby': {'rails': 'rails'},
    'php': {'laravel/framework': 'laravel', 'symfony/framework-bundle': 'symfony'},
    'go': {'github.com/gin-gonic/gin': 'gin', 'github.com/labstack/echo': 'echo',
           'github.com/gofiber/fiber': 'fiber'},
    'rust': {'actix-web': 'actix', 'axum': 'axum', 'tauri': 'tauri'},
    'maven': {'spring-boot': 'spring'},
    'gradle': {'org.springframework.boot': 'spring'},
    'dotnet': {'Microsoft.NET.Sdk.Web': 'aspnetcore'},
    'swift': {'vapor': 'vapor'},
    'dart': {'flutter': 'flutter'},
}
CI_FILES = {'.gitlab-ci.yml': 'gitlab-ci', '.circleci/config.yml': 'circleci',
            'azure-pipelines.yml': 'azure-pipelines', 'Jenkinsfile': 'jenkins',
            'bitbucket-pipelines.yml': 'bitbucket-pipelines'}
DEPLOY_FILES = {'fly.toml': 'fly', 'vercel.json': 'vercel', 'netlify.toml': 'netlify',
                'render.yaml': 'render', 'railway.json': 'railway', 'railway.toml': 'railway',
                'Procfile': 'procfile', 'app.yaml': 'app-engine', 'serverless.yml': 'serverless',
                'serverless.yaml': 'serverless', 'wrangler.toml': 'cloudflare-workers',
                'wrangler.json': 'cloudflare-workers', 'wrangler.jsonc': 'cloudflare-workers',
                'Chart.yaml': 'helm'}
LINTERS = {
    'eslint': ('.eslintrc', '.eslintrc.*', 'eslint.config.*'),
    'prettier': ('.prettierrc', '.prettierrc.*', 'prettier.config.*'),
    'biome': ('biome.json', 'biome.jsonc'),
    'ruff': ('ruff.toml', '.ruff.toml'),
    'flake8': ('.flake8',),
    'mypy': ('mypy.ini', '.mypy.ini'),
    'golangci': ('.golangci.yml', '.golangci.yaml', '.golangci.toml', '.golangci.json'),
    'rustfmt': ('rustfmt.toml', '.rustfmt.toml'),
    'clippy': ('clippy.toml', '.clippy.toml'),
    'rubocop': ('.rubocop.yml',),
    'editorconfig': ('.editorconfig',),
}
LINTER_PATTERNS = [(tool, re.compile('|'.join(translate(p) for p in patterns)))
                   for tool, patterns in LINTERS.items()]
ADR_DIRS = ('docs/adr', 'docs/decisions', 'adr', 'doc/adr')
DOC_EXTS = {'.md', '.markdown', '.mdx', '.rst'}
MARKDOWN_EXTS = {'.md', '.markdown', '.mdx'}
TEST_DIRS = {'test', 'tests', '__tests__', 'spec', 'e2e'}
TEST_NAME = re.compile(r'(test_.+|.+_test|.+\.test|.+\.spec|.+_spec|.+Tests?|tests)\.[^.]+')
ENV_EXAMPLE_SUFFIXES = ('.example', '.sample', '.template')
LIMITS = [
    'Detection is heuristic: confirm each finding in the code before relying on it.',
    'Commands are candidates read from manifests and conventions; none were run.',
    'Dependency and build output directories (node_modules, vendor, dist, build, target, ...) are skipped, even when tracked.',
    'Git-ignored files are not scanned; .env* files are only listed, never read.',
    'Doc drift checks Markdown only; a missing path may describe a file of another project or one created later.',
]

SCHEME = re.compile(r'[A-Za-z][A-Za-z0-9+.\-]*:')
LINK = re.compile(r'\]\(\s*(<[^>\n]*>|[^)\s]+)')
REFERENCE = re.compile(r'\s{0,3}\[(?!\^)[^\]]+\]:\s+(<[^>]*>|\S+)')
CODE_SPAN = re.compile(r'(`+)(.+?)\1')
PATHLIKE = re.compile(r'[\w.\-/+@]+')
LINE_SUFFIX = re.compile(r'(?::\d+(?:[:-]\d+)?|#L\d+(?:-L?\d+)?)$')
STRING = re.compile(r'"((?:[^"\\]|\\.)*)"|\'([^\']*)\'')


class Tree:
    """Read-only view of the scanned project; every path is relative to the root."""

    def __init__(self, root, files, tracked, repo):
        self.root, self.real = root, root.resolve()
        self.files, self.fileset, self.tracked, self.repo = files, set(files), tracked, repo
        self._suffixes = None

    def has_suffix(self, rel):
        """Tell whether a scanned file ends with this path, from any parent folder."""
        if self._suffixes is None:
            self._suffixes = {'/'.join(parts[i:]) for parts in (f.split('/') for f in self.files)
                              for i in range(1, len(parts))}
        return rel in self._suffixes

    def exists(self, rel):
        return os.path.lexists(self.root / rel)

    def read(self, rel):
        """Return the text of a small regular file inside the root, never a .env* file."""
        if basename(rel).startswith('.env'):
            return None
        try:
            real = (self.root / rel).resolve()
            if (real.name.startswith('.env') or not real.is_relative_to(self.real)
                    or not real.is_file()):
                return None
            with open(real, 'rb') as handle:
                data = handle.read(MAX_READ + 1)
        except (OSError, RuntimeError):
            return None
        return None if len(data) > MAX_READ else data.decode('utf-8', 'replace')


def git(root, *args):
    """Return git stdout, or None when Git is missing or the command fails."""
    try:
        result = subprocess.run([*GIT, *args], cwd=root, capture_output=True, timeout=300,
                                env={**os.environ, **GIT_ENV})
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.decode('utf-8', 'replace') if result.returncode == 0 else None


def git_paths(root, *args):
    out = git(root, 'ls-files', '-z', *args)
    return None if out is None else [p for p in out.split('\0') if p]


def utc_date(stamp):
    return datetime.fromtimestamp(int(stamp), timezone.utc).strftime('%Y-%m-%d')


def excluded(path):
    return any(part in EXCLUDED_DIRS for part in path.split('/')[:-1])


def basename(path):
    return path.rsplit('/', 1)[-1]


def suffix(path):
    """Lowercase extension of the last component; a leading dot alone is no extension."""
    return os.path.splitext(basename(path))[1].lower()


def git_facts(root):
    """Return (facts, prefix); prefix is None outside a work tree."""
    if (git(root, 'rev-parse', '--is-inside-work-tree') or '').strip() != 'true':
        return {'is_repo': False}, None
    prefix = (git(root, 'rev-parse', '--show-prefix') or '').strip()
    branch = (git(root, 'symbolic-ref', '--short', '-q', 'HEAD') or '').strip() or None
    facts = {'is_repo': True, 'branch': branch, 'commits': 0, 'first_commit_date': None,
             'last_commit_date': None, 'contributors_count': 0, 'dirty_files': 0}
    if git(root, 'rev-parse', '-q', '--verify', 'HEAD') is not None:
        # Emails stay in memory to count distinct contributors; none is reported.
        log = git(root, 'log', '--format=%ct %aE', 'HEAD', *(('--', '.') if prefix else ())) or ''
        stamps, emails = [], set()
        for line in log.splitlines():
            stamp, _, email = line.partition(' ')
            if stamp.isdigit():
                stamps.append(int(stamp))
                emails.add(email.strip().lower())
        if stamps:
            facts.update(commits=len(stamps), contributors_count=len(emails),
                         first_commit_date=utc_date(min(stamps)), last_commit_date=utc_date(max(stamps)))
    status = git(root, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--', '.') or ''
    tokens, dirty = iter(status.split('\0')), 0
    for entry in tokens:
        if len(entry) > 3:
            dirty += 1
            if 'R' in entry[:2] or 'C' in entry[:2]:
                next(tokens, None)  # Skip the original path of a rename or copy.
    facts['dirty_files'] = dirty
    return facts, prefix


def list_files(root, repo, max_files):
    """Return (sorted scanned files, truncated, tracked set, ignored .env* paths)."""
    if repo:
        cached = git_paths(root, '--cached')
        others = git_paths(root, '--others', '--exclude-standard')
        if cached is not None and others is not None:
            files = []
            for path in sorted(set(cached) | set(others)):
                full = root / path
                if excluded(path) or not (full.is_file() or full.is_symlink()):
                    continue
                if len(files) == max_files:
                    return files, True, set(cached), ignored_env(root)
                files.append(path)
            return files, False, set(cached), ignored_env(root)
    files = []
    for current, dirs, names in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED_DIRS)
        rel = os.path.relpath(current, root)
        base = '' if rel == '.' else rel.replace(os.sep, '/') + '/'
        for name in sorted(names):
            if name == '.git':
                continue
            if len(files) == max_files:
                return sorted(files), True, set(), []
            files.append(base + name)
    return sorted(files), False, set(), []


def ignored_env(root):
    """List git-ignored .env* files by name only; ignored directories are not entered."""
    out = git_paths(root, '--others', '--ignored', '--exclude-standard', '--directory') or []
    return [p for p in out if not p.endswith('/') and not excluded(p)
            and basename(p).startswith('.env')]


def languages(tree):
    counts = {}
    for path in tree.files:
        language = NAMED_LANGUAGES.get(basename(path)) or LANGUAGES.get(suffix(path))
        if language:
            counts[language] = counts.get(language, 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:TOP_LANGUAGES]
    return [{'language': language, 'files': count} for language, count in ranked]


# Manifests -----------------------------------------------------------------

def light_toml(text):
    """Parse the TOML subset needed for detection when tomllib is unavailable."""
    data = {}
    table = data
    lines = iter(text.splitlines())
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        header = re.fullmatch(r'(\[\[?)\s*([^\[\]]+?)\s*\]\]?\s*(?:#.*)?', line)
        if header:
            keys = [k.strip().strip('"\'') for k in header.group(2).split('.')]
            table = data
            for key in keys[:-1]:
                table = table.setdefault(key, {})
                table = table[-1] if isinstance(table, list) and table else table
                table = table if isinstance(table, dict) else {}
            if header.group(1) == '[[':
                rows = table.setdefault(keys[-1], [])
                rows = rows if isinstance(rows, list) else []
                rows.append({})
                table = rows[-1]
            else:
                table = table.setdefault(keys[-1], {})
                table = table if isinstance(table, dict) else {}
            continue
        key, sep, value = line.partition('=')
        if not sep:
            continue
        keys = [k.strip().strip('"\'') for k in key.split('.')]
        value = value.strip()
        if value.startswith('['):
            depth = STRING.sub('', value).count('[') - STRING.sub('', value).count(']')
            while depth > 0:
                more = next(lines, None)
                if more is None:
                    break
                value += '\n' + more
                depth += STRING.sub('', more).count('[') - STRING.sub('', more).count(']')
            parsed = [a if a else b for a, b in STRING.findall(value)]
        elif value.startswith('{'):
            parsed = {k.strip('"\''): '' for k in re.findall(r'([\w.\-]+|"[^"]*")\s*=', STRING.sub('""', value))}
        elif value.startswith(('"""', "'''")):
            quote = value[:3]
            while value.count(quote) < 2:
                more = next(lines, None)
                if more is None:
                    break
                value += '\n' + more
            parsed = ''
        else:
            match = STRING.match(value)
            parsed = (match.group(1) or match.group(2) or '') if match else value.split('#')[0].strip()
        target = table
        for part in keys[:-1]:
            target = target.setdefault(part, {})
            target = target if isinstance(target, dict) else {}
        target[keys[-1]] = parsed
    return data


def load_toml(text):
    if tomllib is None:
        return light_toml(text)
    try:
        return tomllib.loads(text)
    except (tomllib.TOMLDecodeError, ValueError):
        return None


def load_json(text):
    try:
        data = json.loads(text)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def subtable(data, *keys):
    for key in keys:
        data = data.get(key) if isinstance(data, dict) else None
    return data if isinstance(data, dict) else {}


def keys_of(*tables):
    return {str(k) for t in tables if isinstance(t, dict) for k in t}


def pep508(spec):
    match = re.match(r'\s*([A-Za-z0-9][A-Za-z0-9._\-]*)', spec) if isinstance(spec, str) else None
    return re.sub(r'[-_.]+', '-', match.group(1)).lower() if match else None


def manifest_kind(path):
    name = basename(path)
    fixed = {'package.json': 'node', 'pyproject.toml': 'python', 'setup.py': 'python',
             'go.mod': 'go', 'Cargo.toml': 'rust', 'Gemfile': 'ruby', 'composer.json': 'php',
             'pom.xml': 'maven', 'build.gradle': 'gradle', 'build.gradle.kts': 'gradle',
             'Package.swift': 'swift', 'pubspec.yaml': 'dart', 'deno.json': 'deno',
             'Makefile': 'make', 'makefile': 'make', 'GNUmakefile': 'make',
             'justfile': 'just', 'Justfile': 'just', '.justfile': 'just'}
    if name in fixed:
        return fixed[name]
    if fnmatchcase(name, 'requirements*.txt'):
        return 'python'
    if name.endswith('.csproj'):
        return 'dotnet'
    return None


def parse_manifest(kind, name, text):
    """Return scripts, dependency names, runner tasks and tool hints."""
    out = {'scripts': set(), 'deps': set(), 'tasks': [], 'tools': set(), 'pytest': False,
           'pm': None, 'error': False}
    if kind in ('node', 'php', 'deno'):
        data = load_json(text)
        if data is None:
            out['error'] = True
            return out
        if kind == 'deno':
            out['scripts'] = keys_of(data.get('tasks'))
            out['tasks'] = [(n, f'deno task {n}') for n in out['scripts']]
        elif kind == 'php':
            out['scripts'] = keys_of(data.get('scripts'))
            out['deps'] = keys_of(data.get('require'), data.get('require-dev'))
            out['tasks'] = [(n, f'composer run {n}') for n in out['scripts']]
        else:
            scripts = data.get('scripts') if isinstance(data.get('scripts'), dict) else {}
            out['scripts'] = {k for k, v in scripts.items() if isinstance(v, str)}
            out['deps'] = keys_of(data.get('dependencies'), data.get('devDependencies'),
                                  data.get('optionalDependencies'))
            manager = data.get('packageManager')
            out['pm'] = manager.split('@')[0] if isinstance(manager, str) and manager else None
            out['tools'] = {tool for key, tool in (('eslintConfig', 'eslint'), ('prettier', 'prettier'))
                            if key in data}
        return out
    if kind in ('python', 'rust') and name.endswith('.toml'):
        data = load_toml(text)
        if data is None:
            out['error'] = True
            return out
        tool = subtable(data, 'tool')
        if kind == 'rust':
            out['deps'] = keys_of(data.get('dependencies'), data.get('dev-dependencies'),
                                  data.get('build-dependencies'), subtable(data, 'workspace', 'dependencies'))
            for target in subtable(data, 'target').values():
                out['deps'] |= keys_of(subtable(target, 'dependencies'))
            bins = data.get('bin') if isinstance(data.get('bin'), list) else []
            out['scripts'] = {b['name'] for b in bins if isinstance(b, dict) and isinstance(b.get('name'), str)}
            if subtable(data, 'lints', 'clippy') or subtable(data, 'workspace', 'lints', 'clippy'):
                out['tools'].add('clippy')
            return out
        project = subtable(data, 'project')
        declared = project.get('dependencies')
        specs = list(declared) if isinstance(declared, list) else []
        for group in subtable(project, 'optional-dependencies').values():
            specs += group if isinstance(group, list) else []
        for group in subtable(data, 'dependency-groups').values():
            specs += group if isinstance(group, list) else []
        for group in subtable(tool, 'pdm', 'dev-dependencies').values():
            specs += group if isinstance(group, list) else []
        poetry = subtable(tool, 'poetry')
        specs += list(keys_of(poetry.get('dependencies'), poetry.get('dev-dependencies')))
        for group in subtable(poetry, 'group').values():
            specs += list(keys_of(subtable(group, 'dependencies')))
        out['deps'] = {d for d in map(pep508, specs) if d and d != 'python'}
        runners = (('pdm run {}', subtable(tool, 'pdm', 'scripts')), ('poe {}', subtable(tool, 'poe', 'tasks')),
                   ('task {}', subtable(tool, 'taskipy', 'tasks')))
        for template, tasks in runners:
            out['tasks'] += [(n, template.format(n)) for n in tasks if n != '_']
        for env, settings in subtable(tool, 'hatch', 'envs').items():
            prefix = '' if env == 'default' else f'{env}:'
            out['tasks'] += [(n, f'hatch run {prefix}{n}') for n in subtable(settings, 'scripts')]
        out['scripts'] = keys_of(project.get('scripts'), poetry.get('scripts')) | {n for n, _ in out['tasks']}
        out['tools'] = {t for t in ('ruff', 'black', 'mypy', 'flake8') if t in tool}
        out['pytest'] = 'pytest' in tool or 'pytest' in out['deps']
        return out
    if kind == 'python' and name == 'setup.py':
        block = re.search(r'install_requires\s*=\s*\[(.*?)\]', text, re.S)
        out['deps'] = {pep508(a or b) for a, b in STRING.findall(block.group(1))} - {None} if block else set()
    elif kind == 'python':
        lines = (line.split('#')[0].strip() for line in text.splitlines())
        out['deps'] = {pep508(line) for line in lines if line and not line.startswith(('-', 'http', 'git+'))} - {None}
    elif kind == 'go':
        paths = re.findall(r'^\s*(?:require\s+)?([\w.\-~/]+\.[\w.\-~/]+)\s+v\d', text, re.M)
        out['deps'] = {re.sub(r'/v\d+$', '', p) for p in paths}
    elif kind == 'ruby':
        out['deps'] = set(re.findall(r'^\s*gem\s+["\']([^"\']+)["\']', text, re.M))
    elif kind == 'maven':
        if re.search(r'<artifactId>\s*spring-boot', text):
            out['deps'].add('spring-boot')
    elif kind == 'gradle':
        out['deps'] = set(re.findall(r'["\']([\w.\-]+:[\w.\-]+)(?::[^"\']*)?["\']', text))
        if 'org.springframework.boot' in text:
            out['deps'].add('org.springframework.boot')
    elif kind == 'dotnet':
        out['deps'] = set(re.findall(r'<PackageReference\s+Include="([^"]+)"', text))
        out['deps'] |= set(re.findall(r'<Project\s+Sdk="([^"]+)"', text))
    elif kind == 'swift':
        urls = re.findall(r'\.package\([^)]*?url:\s*"([^"]+)"', text, re.S)
        out['deps'] = {basename(u.rstrip('/')).removesuffix('.git').lower() for u in urls}
    elif kind == 'dart':
        section = None
        for line in text.splitlines():
            top = re.match(r'([A-Za-z_]\w*):', line)
            if top:
                section = top.group(1)
            elif section in ('dependencies', 'dev_dependencies'):
                dep = re.match(r'  ([A-Za-z_]\w*):', line)
                if dep:
                    out['deps'].add(dep.group(1))
    elif kind == 'make':
        for line in text.splitlines():
            match = re.match(r'([A-Za-z0-9_][\w.\-/]*(?:[ \t]+[A-Za-z0-9_][\w.\-/]*)*)[ \t]*::?(?![:=])', line)
            if match:  # Keep named targets, not file targets such as main.o.
                out['scripts'] |= {t for t in match.group(1).split() if re.fullmatch(r'[\w\-]+', t)}
        out['tasks'] = [(n, f'make {n}') for n in out['scripts']]
    elif kind == 'just':
        for line in text.splitlines():
            match = re.match(r'@?([A-Za-z_][\w\-]*)(?:[ \t]+[^:\n]*)?:(?!=)', line)
            if match and match.group(1) not in ('set', 'alias', 'export', 'import', 'mod'):
                out['scripts'].add(match.group(1))
        out['tasks'] = [(n, f'just {n}') for n in out['scripts']]
    return out


def command_kind(name):
    lower = name.lower()
    for candidate in (lower, lower.split(':')[0], re.split(r'[:_.\-]', lower)[0]):
        for kind in KINDS:
            if candidate in KIND_NAMES[kind]:
                return kind
    return None


def node_manager(tree, folder, declared):
    if declared in ('npm', 'pnpm', 'yarn', 'bun'):
        return declared
    locks = (('pnpm-lock.yaml', 'pnpm'), ('yarn.lock', 'yarn'), ('bun.lockb', 'bun'),
             ('bun.lock', 'bun'), ('package-lock.json', 'npm'), ('npm-shrinkwrap.json', 'npm'))
    current = folder  # Nearest lockfile wins, up to the root (workspaces).
    while True:
        for lock, manager in locks:
            if posixpath.join(current, lock) in tree.fileset:
                return manager
        if not current:
            return 'npm'
        current = posixpath.dirname(current)


def has_ancestor(folder, folders):
    while folder:
        folder = posixpath.dirname(folder)
        if folder in folders:
            return True
    return False


def stack(tree):
    """Return manifests, frameworks, commands and manifest-declared tool hints."""
    manifests, frameworks, commands, tools = [], [], {}, []
    found = [(p, k) for p, k in ((p, manifest_kind(p)) for p in tree.files) if k]
    folders = {}
    for path, kind in found:
        if kind in ('rust', 'maven', 'gradle'):
            folders.setdefault(kind, set()).add(posixpath.dirname(path))
    for path, kind in found:
        name, folder = basename(path), posixpath.dirname(path)
        cwd = folder or '.'
        text = tree.read(path)
        parsed = parse_manifest(kind, name, text) if text is not None else None
        entry = {'path': path, 'kind': kind, 'scripts': [], 'dependencies': 0}
        if parsed is None or parsed['error']:
            entry['error'] = 'unreadable' if parsed is None else 'unparseable'
            manifests.append(entry)
            continue
        entry['scripts'] = sorted(parsed['scripts'])[:MAX_ITEMS]
        entry['dependencies'] = len(parsed['deps'])
        manifests.append(entry)
        known = FRAMEWORKS.get(kind, {})
        frameworks += [{'name': known[d], 'source': path} for d in parsed['deps'] if d in known]
        tools += [{'tool': tool, 'source': path} for tool in parsed['tools']]
        candidates = []
        if kind == 'node':
            manager = node_manager(tree, folder, parsed['pm'])
            for script in parsed['scripts']:
                lifecycle = re.match(r'(pre|post)(.+)', script)
                if not (lifecycle and lifecycle.group(2) in parsed['scripts']):
                    candidates.append((script, f'{manager} run {script}', 'script'))
        else:
            basis = 'target' if kind in ('make', 'just') else 'script'
            candidates += [(n, command, basis) for n, command in parsed['tasks']]
        for script, command, basis in candidates:
            category = command_kind(script)
            if category:
                commands.setdefault((category, cwd, command), {'kind': category, 'command': command,
                                                               'cwd': cwd, 'source': path, 'basis': basis})
        conventions = []
        if kind == 'go':
            conventions = [('test', 'go test ./...'), ('build', 'go build ./...')]
        elif kind == 'rust' and not has_ancestor(folder, folders.get('rust', set())):
            conventions = [('test', 'cargo test'), ('build', 'cargo build')]
        elif kind == 'maven' and not has_ancestor(folder, folders.get('maven', set())):
            wrapper = './mvnw' if posixpath.join(folder, 'mvnw') in tree.fileset else 'mvn'
            conventions = [('test', f'{wrapper} test'), ('build', f'{wrapper} package')]
        elif kind == 'gradle' and not has_ancestor(folder, folders.get('gradle', set())):
            wrapper = './gradlew' if posixpath.join(folder, 'gradlew') in tree.fileset else 'gradle'
            conventions = [('test', f'{wrapper} test'), ('build', f'{wrapper} build')]
        elif kind == 'swift':
            conventions = [('test', 'swift test'), ('build', 'swift build')]
        elif kind == 'dotnet':
            conventions = [('test', 'dotnet test'), ('build', 'dotnet build')]
        elif kind == 'dart':
            conventions = [('test', 'flutter test' if 'flutter' in parsed['deps'] else 'dart test')]
        elif kind == 'python' and parsed['pytest']:
            conventions = [('test', 'pytest')]
        for category, command in conventions:
            commands.setdefault((category, cwd, command), {'kind': category, 'command': command,
                                                           'cwd': cwd, 'source': path, 'basis': 'convention'})
    ordered = sorted(commands.values(), key=lambda c: (KINDS.index(c['kind']), c['cwd'] != '.',
                                                       c['cwd'], c['command'], c['source']))
    frameworks = sorted({(f['name'], f['source']): f for f in frameworks}.values(),
                        key=lambda f: (f['name'], f['source']))
    return manifests, frameworks, ordered, tools


# Delivery, tests, environment ------------------------------------------------

def ci_files(tree):
    found = []
    for path in tree.files:
        parts = path.split('/')
        if (len(parts) == 3 and parts[:2] == ['.github', 'workflows']
                and parts[2].endswith(('.yml', '.yaml'))):
            found.append({'path': path, 'provider': 'github-actions'})
        elif path in CI_FILES:
            found.append({'path': path, 'provider': CI_FILES[path]})
    return found


def deploy_files(tree):
    found = {}
    for path in tree.files:
        parts = path.split('/')
        name = parts[-1]
        kind = None
        if name.startswith('Dockerfile'):
            kind = 'docker'
        elif fnmatchcase(name, 'docker-compose*.y*ml') or fnmatchcase(name, 'compose.y*ml'):
            kind = 'docker-compose'
        elif name in DEPLOY_FILES:
            kind = DEPLOY_FILES[name]
        elif name.endswith('.tf'):  # One entry per Terraform module directory.
            path, kind = '/'.join(parts[:-1]) + '/' if len(parts) > 1 else './', 'terraform'
        elif name.endswith(('.yaml', '.yml')):
            for index, part in enumerate(parts[:-1]):
                if part in ('k8s', 'kubernetes'):
                    path, kind = '/'.join(parts[:index + 1]) + '/', 'kubernetes'
                    break
        if kind:
            found[path] = {'path': path, 'kind': kind}
    return [found[k] for k in sorted(found)]


def test_layout(tree):
    dirs, count = set(), 0
    for path in tree.files:
        parts = path.split('/')
        name, ext = parts[-1], suffix(path)
        for index, part in enumerate(parts[:-1]):
            if part in TEST_DIRS:
                dirs.add('/'.join(parts[:index + 1]))
                break
        if ext in CODE_EXTS and (TEST_NAME.fullmatch(name) or '__tests__' in parts[:-1]
                                 or (ext == '.rs' and len(parts) > 1 and parts[-2] == 'tests')
                                 or ext == '.bats'):
            count += 1
    return {'dirs': sorted(dirs), 'files': count}


def env_files(tree, ignored):
    """Classify .env* files by name and Git tracking; contents are never opened."""
    result = {'examples': [], 'untracked_env_files': [], 'tracked_env_files': []}
    for path in sorted(set(tree.files) | set(ignored)):
        name = basename(path)
        if not name.startswith('.env'):
            continue
        if name.lower().endswith(ENV_EXAMPLE_SUFFIXES):
            result['examples'].append(path)
        elif path in tree.tracked:
            result['tracked_env_files'].append(path)
        else:
            result['untracked_env_files'].append(path)
    return result


# Docs and drift ------------------------------------------------------------

def is_doc(path):
    parts = path.split('/')
    name = parts[-1]
    stem = name.lower().split('.')[0]
    if len(parts) == 1 and stem in ('license', 'licence', 'copying'):
        return True
    if suffix(name) not in DOC_EXTS:
        return False
    return (len(parts) == 1 or parts[0] in ('docs', 'doc', '.github')
            or any(path.startswith(d + '/') for d in ADR_DIRS))


def doc_kind(path):
    stem = basename(path).lower().split('.')[0].replace('_', '-')
    if stem == 'readme':
        return 'readme'
    if any(path.startswith(d + '/') for d in ADR_DIRS):
        return 'adr'
    kinds = (('contributing', {'contributing'}),
             ('changelog', {'changelog', 'changes', 'history', 'news', 'releases', 'release-notes'}),
             ('license', {'license', 'licence', 'copying'}), ('security', {'security'}),
             ('agents', {'agents', 'claude', 'gemini', 'copilot-instructions'}),
             ('code-of-conduct', {'code-of-conduct'}))
    for kind, stems in kinds:
        if stem in stems:
            return kind
    return 'architecture' if stem.startswith('architecture') else 'other'


def doc_dates(root, prefix, paths):
    """Find each tracked doc's last commit date in one history walk."""
    wanted = {prefix + p: p for p in paths}
    found = {}
    if not wanted:
        return found
    try:
        proc = subprocess.Popen([*GIT, 'log', '--format=%x01%ct', '--name-only', '-z', 'HEAD', '--', *paths],
                                cwd=root, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                env={**os.environ, **GIT_ENV})
    except OSError:
        return found
    stamp, pending = None, b''
    try:
        for chunk in iter(lambda: proc.stdout.read(65536), b''):
            *tokens, pending = (pending + chunk).split(b'\0')
            for token in tokens:
                token = token.lstrip(b'\n')
                if token.startswith(b'\x01'):
                    stamp = token[1:].strip()
                elif stamp and stamp.isdigit():
                    path = wanted.get(token.decode('utf-8', 'replace'))
                    if path and path not in found:
                        found[path] = utc_date(stamp)
            if len(found) == len(wanted):
                break
    finally:
        proc.kill()
        proc.stdout.close()
        proc.wait()
    return found


def inside(path):
    return path not in ('', '..') and not path.startswith('../')


def broken_link(raw, folder, tree):
    target = raw[1:-1].strip() if raw.startswith('<') and raw.endswith('>') else raw
    # Only relative links: URLs, anchors and root-relative or absolute paths are skipped.
    if (not target or target.startswith(('#', '/')) or SCHEME.match(target)
            or any(c in target for c in '{}$')):
        return None
    path = unquote(target.split('#', 1)[0].split('?', 1)[0])
    if not path:
        return None
    resolved = posixpath.normpath(posixpath.join(folder, path))
    if resolved != '.' and not inside(resolved):
        return None  # Outside the root: not checkable here.
    return None if tree.exists(resolved) else target


def missing_path(token, folder, tree):
    token = LINE_SUFFIX.sub('', token.strip())
    if not PATHLIKE.fullmatch(token) or token.startswith(('/', '@', '-')):
        return None
    if not (token.startswith('./') or ('/' in token and suffix(token) in PATH_EXTS)):
        return None
    parts = [p for p in token.split('/') if p not in ('', '.')]
    if not parts or any(p in EXCLUDED_DIRS for p in parts):
        return None
    if len(parts) > 1 and '.' in parts[0] and not parts[0].startswith('.'):
        return None  # Looks like a host or module path (github.com/...).
    candidates = {posixpath.normpath(posixpath.join(folder, token)), posixpath.normpath(token)}
    checkable = [c for c in candidates if c == '.' or inside(c)]
    if not checkable or any(tree.exists(c) for c in checkable):
        return None
    # Docs often cite paths relative to a sub-project; any matching file is enough.
    return None if tree.has_suffix('/'.join(parts)) else token


def drift(doc, text, tree):
    entries, fence = set(), None
    folder = posixpath.dirname(doc)
    for number, line in enumerate(text.splitlines(), 1):
        marker = re.match(r' {0,3}(`{3,}|~{3,})', line)
        if marker:
            char = marker.group(1)[0]
            fence = char if fence is None else None if fence == char else fence
            continue
        if fence:
            continue
        plain = CODE_SPAN.sub(' ', line)
        links = [m.group(1) for m in LINK.finditer(plain)]
        reference = REFERENCE.match(plain)
        if reference:
            links.append(reference.group(1))
        for raw in links:
            target = broken_link(raw, folder, tree)
            if target:
                entries.add((doc, number, 'broken-link', target))
        for match in CODE_SPAN.finditer(line):
            target = missing_path(match.group(2), folder, tree)
            if target:
                entries.add((doc, number, 'missing-path', target))
    return entries


def documentation(tree, prefix):
    candidates = sorted((p for p in tree.files if is_doc(p)), key=lambda p: (p.count('/'), p))
    capped = len(candidates) > MAX_ITEMS
    selected = sorted(candidates[:MAX_ITEMS])
    dates = doc_dates(tree.root, prefix, [p for p in selected if p in tree.tracked]) if tree.repo else {}
    docs, issues = [], set()
    for path in selected:
        text = tree.read(path)
        entry = {'path': path, 'kind': doc_kind(path), 'words': len(text.split()) if text is not None else None}
        if tree.repo:
            entry['last_commit_date'] = dates.get(path)
        docs.append(entry)
        if text is not None and suffix(path) in MARKDOWN_EXTS:
            issues |= drift(path, text, tree)
    ordered = [{'doc': d, 'line': n, 'issue': i, 'target': t} for d, n, i, t in sorted(issues)]
    return docs, {'entries': ordered[:MAX_DRIFT], 'total': len(ordered),
                  'truncated': len(ordered) > MAX_DRIFT}, capped


def conventions(tree, manifest_tools):
    tools = {(t['tool'], t['source']) for t in manifest_tools}
    folders = set()  # Folders up to two levels deep, enough for docs and ADR dirs.
    for path in tree.files:
        name, parts = basename(path), path.split('/')
        folders.update('/'.join(parts[:depth]) for depth in (1, 2) if len(parts) > depth)
        tools |= {(tool, path) for tool, pattern in LINTER_PATTERNS if pattern.match(name)}
        if name in ('setup.cfg', 'tox.ini'):
            text = tree.read(path) or ''
            tools |= {(tool, path) for tool in ('flake8', 'mypy') if f'[{tool}' in text}
    return {'docs_dir': next((d for d in ('docs', 'doc') if d in folders), None),
            'adr_dir': next((d for d in ADR_DIRS if d in folders), None),
            'linters_and_formatters': [{'tool': t, 'source': s} for t, s in sorted(tools)]}


def workflow_state(root):
    base = root / '.workflow'

    def count(folder, files=False):
        try:
            entries = list(os.scandir(base / folder))
        except OSError:
            return 0
        return sum(1 for e in entries if not e.name.startswith('.') and (
            e.is_file(follow_symlinks=False) and e.name.endswith('.md') if files
            else e.is_dir(follow_symlinks=False)))
    present = base.is_dir() and not base.is_symlink()
    return {'present': present, 'project_md': present and (base / 'project.md').is_file(),
            'config': present and (base / 'config.json').is_file(),
            'changes': count('changes') if present else 0,
            'archived_changes': count('archive') if present else 0,
            'specs': count('specs', files=True) if present else 0}


def scan(root, max_files=MAX_FILES):
    """Return the schema_version 1 facts for one project root (read-only)."""
    root = Path(root).resolve()
    if not root.is_dir():
        raise ValueError('Use an existing project directory.')
    facts, prefix = git_facts(root)
    files, truncated, tracked, ignored = list_files(root, facts['is_repo'], max_files)
    tree = Tree(root, files, tracked, facts['is_repo'])
    manifests, frameworks, commands, manifest_tools = stack(tree)
    docs, doc_drift, docs_capped = documentation(tree, prefix or '')
    tests, env, style = test_layout(tree), env_files(tree, ignored), conventions(tree, manifest_tools)
    capped = ['docs'] if docs_capped else []

    def cap(name, items):
        if len(items) > MAX_ITEMS:
            capped.append(name)
        return items[:MAX_ITEMS]
    sections = {name: cap(name, items) for name, items in (
        ('manifests', manifests), ('frameworks', frameworks), ('commands', commands),
        ('ci', ci_files(tree)), ('deploy', deploy_files(tree)))}
    tests['dirs'] = cap('tests.dirs', tests['dirs'])
    env = {key: cap(f'env.{key}', paths) for key, paths in env.items()}
    style['linters_and_formatters'] = cap('conventions.linters_and_formatters', style['linters_and_formatters'])
    limits = list(LIMITS)
    if truncated:
        limits.append(f'Only the first {max_files} files in sorted order were scanned; counts are partial.')
    if not facts['is_repo']:
        limits.append('No Git work tree: history, tracking and doc dates are unavailable.')
    if tomllib is None:
        limits.append('TOML was read with a light fallback parser (Python < 3.11); details may be missing.')
    return {
        'schema_version': SCHEMA_VERSION,
        'git': facts,
        'size': {'files': len(files), 'truncated': truncated, 'max_files': max_files,
                 'capped_lists': sorted(capped)},
        'languages': languages(tree),
        **sections,
        'tests': tests,
        'env': env,
        'docs': docs,
        'doc_drift': doc_drift,
        'conventions': style,
        'workflow': workflow_state(root),
        'limits': limits,
    }


# Rendering -----------------------------------------------------------------

def code(path):
    return '`' + str(path).replace('`', "'") + '`'


def listing(items, limit):
    shown = ', '.join(items[:limit])
    return shown + (f', +{len(items) - limit} more' if len(items) > limit else '') if items else 'none'


def render_markdown(r):
    g, size = r['git'], r['size']
    lines = ['# Project scan', '',
             'Read-only, heuristic facts. Confirm them in the code before relying on them.', '',
             '## Repository']
    if g['is_repo']:
        span = (f"{g['commits']} commits ({g['first_commit_date']} to {g['last_commit_date']})"
                if g['commits'] else 'no commits')
        branch = code(g['branch']) if g['branch'] else 'detached HEAD'
        lines.append(f"- Git: branch {branch}, {span}, {g['contributors_count']} contributors, "
                     f"{g['dirty_files']} dirty files.")
    else:
        lines.append('- Git: not a Git work tree.')
    lines.append(f"- Files: {size['files']} scanned" +
                 (f", truncated at {size['max_files']}." if size['truncated'] else '.'))
    lines.append('- Languages: ' + listing([f"{l['language']} {l['files']}" for l in r['languages']], 8) + '.')
    lines += ['', '## Stack']
    manifests = []
    for m in r['manifests']:
        detail = m['kind'] + (f"; {m['error']}" if m.get('error') else '')
        if m['scripts']:
            detail += '; ' + listing(m['scripts'], 6)
        manifests.append(f"{code(m['path'])} ({detail})")
    if len(manifests) < 2:
        lines.append('- Manifests: ' + (manifests[0] if manifests else 'none') + '.')
    else:
        lines.append(f'- Manifests ({len(manifests)}):')
        lines += [f'  - {m}.' for m in manifests[:6]]
        if len(manifests) > 6:
            lines.append(f'  - +{len(manifests) - 6} more in the JSON output.')
    frameworks = [f"{f['name']} ({code(f['source'])})" for f in r['frameworks']]
    lines.append('- Frameworks: ' + listing(frameworks, 8) + '.')
    lines += ['', '## Commands (detected, not run)']
    for c in r['commands'][:8]:
        where = '' if c['cwd'] == '.' else f" in {code(c['cwd'])}"
        lines.append(f"- {c['kind']}: {code(c['command'])}{where} ({c['basis']}, {code(c['source'])}).")
    if not r['commands']:
        lines.append('- None detected.')
    elif len(r['commands']) > 8:
        lines.append(f"- +{len(r['commands']) - 8} more in the JSON output.")
    tests = r['tests']
    lines += ['', '## Delivery',
              '- CI: ' + listing([f"{code(c['path'])} ({c['provider']})" for c in r['ci']], 6) + '.',
              '- Deploy: ' + listing([f"{code(d['path'])} ({d['kind']})" for d in r['deploy']], 6) + '.',
              f"- Tests: {tests['files']} test files; directories: " + listing([code(d) for d in tests['dirs']], 6) + '.',
              '- Linters and formatters: ' + listing(
                  [f"{t['tool']} ({code(t['source'])})" for t in r['conventions']['linters_and_formatters']], 8) + '.']
    env = r['env']
    lines += ['', '## Environment (names only, contents never read)',
              '- Examples: ' + listing([code(p) for p in env['examples']], 6) + '.',
              '- Untracked env files: ' + listing([code(p) for p in env['untracked_env_files']], 6) + '.']
    if env['tracked_env_files']:
        lines.append('- **Risk:** Git tracks env files: ' + listing([code(p) for p in env['tracked_env_files']], 6) + '.')
    else:
        lines.append('- Tracked env files: none.')
    conv, drift_info = r['conventions'], r['doc_drift']
    lines += ['', '## Docs',
              f"- {len(r['docs'])} docs; docs dir: {code(conv['docs_dir']) if conv['docs_dir'] else 'none'}; "
              f"ADR dir: {code(conv['adr_dir']) if conv['adr_dir'] else 'none'}."]
    key_docs = [d for d in r['docs'] if d['kind'] != 'other']
    for d in key_docs[:8]:
        date = f", {d['last_commit_date']}" if d.get('last_commit_date') else ''
        words = f"{d['words']} words" if d['words'] is not None else 'unread'
        lines.append(f"- {d['kind']}: {code(d['path'])} ({words}{date}).")
    if len(key_docs) > 8:
        lines.append(f'- +{len(key_docs) - 8} more key docs in the JSON output.')
    others = [code(d['path']) for d in r['docs'] if d['kind'] == 'other']
    if others:
        lines.append(f'- Other docs ({len(others)}): ' + listing(others, 5) + '.')
    if drift_info['total']:
        lines.append(f"- Drift: {drift_info['total']} entries" +
                     (f" (first {MAX_DRIFT} kept)" if drift_info['truncated'] else '') + ':')
        lines += [f"  - {code(e['doc'] + ':' + str(e['line']))} {e['issue']} {code(e['target'])}"
                  for e in drift_info['entries'][:5]]
        if drift_info['total'] > 5:
            lines.append('  - More in the JSON output.')
    else:
        lines.append('- Drift: none detected.')
    w = r['workflow']
    lines += ['', '## Workflow']
    if w['present']:
        lines.append(f"- `.workflow/` present; project.md: {'yes' if w['project_md'] else 'no'}; "
                     f"changes: {w['changes']} active, {w['archived_changes']} archived; specs: {w['specs']}.")
    else:
        lines.append('- `.workflow/` absent.')
    lines += ['', '## Limits'] + [f'- {limit}' for limit in r['limits']]
    return '\n'.join(lines) + '\n'


DOC_BUDGETS = {
    'index': 450, 'prd': 900, 'system-design': 1350, 'c4': 900, 'tdr': 1200,
    'adr': 600, 'contract': 600, 'runbook': 750, 'postmortem': 900, 'standard': 3500,
}
REQUIRED_FRONTMATTER = ('doc_type', 'id', 'status', 'owner', 'updated')
VALID_DOC_STATUSES = {'draft', 'proposed', 'accepted', 'superseded', 'deprecated'}


def _parse_frontmatter(text):
    lines = text.lstrip('\ufeff').replace('\r\n', '\n').split('\n')
    if not lines or lines[0].strip() != '---':
        return None
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == '---'), None)
    if end is None:
        return None
    meta = {}
    for raw in lines[1:end]:
        s = raw.strip()
        if not s or s.startswith('#') or ':' not in s:
            continue
        k, _, v = s.partition(':')
        v = v.split('#', 1)[0].strip().strip('"\'')
        meta[k.strip()] = v
    return meta


def check_docs_standard(root, max_files=MAX_FILES):
    """Deterministic, 0-LLM-token check of docs/ against Stip's Human+Agent Engineering Docs Standard."""
    root = Path(root).resolve()
    result = scan(root, max_files)
    docs_dir = root / 'docs'
    issues = []
    checked = 0
    index_path = docs_dir / 'INDEX.md'
    index_text = index_path.read_text(encoding='utf-8', errors='replace') if index_path.is_file() else ''
    if docs_dir.is_dir() and not index_path.is_file():
        issues.append({'doc': 'docs/INDEX.md', 'issue': 'missing-index', 'detail': 'Create docs/INDEX.md to route humans and agents by scope.'})
    skip_parts = {'archive', 'templates', 'evaluations', 'mockups', 'launch'}
    if docs_dir.is_dir():
        for path in sorted(docs_dir.rglob('*.md')):
            rel = path.relative_to(root).as_posix()
            rel_in_docs = path.relative_to(docs_dir).as_posix()
            if any(part in skip_parts for part in path.relative_to(docs_dir).parts):
                continue
            checked += 1
            text = path.read_text(encoding='utf-8', errors='replace')
            meta = _parse_frontmatter(text)
            est_tok = (len(text) + 3) // 4
            if meta is None:
                issues.append({'doc': rel, 'issue': 'missing-frontmatter', 'detail': 'Add YAML frontmatter (doc_type, id, status, owner, updated).'})
            else:
                missing = [k for k in REQUIRED_FRONTMATTER if not meta.get(k)]
                if missing:
                    issues.append({'doc': rel, 'issue': 'incomplete-frontmatter', 'detail': 'Missing keys: ' + ', '.join(missing)})
                status = meta.get('status', '')
                if status and status not in VALID_DOC_STATUSES:
                    issues.append({'doc': rel, 'issue': 'invalid-status', 'detail': f'Unknown status {status!r}.'})
                budget = None
                if meta.get('token_budget', '').isdigit():
                    budget = int(meta['token_budget'])
                elif meta.get('doc_type') in DOC_BUDGETS:
                    budget = DOC_BUDGETS[meta['doc_type']]
                if budget and est_tok > budget:
                    issues.append({'doc': rel, 'issue': 'over-token-budget', 'detail': f'~{est_tok} tok exceeds budget of {budget} tok.'})
            if path != index_path and index_text and rel_in_docs not in index_text and rel not in index_text:
                if not (meta and meta.get('status') in ('deprecated', 'superseded')):
                    issues.append({'doc': rel, 'issue': 'orphan-doc', 'detail': 'Not linked from docs/INDEX.md.'})
    for d in result['doc_drift']['entries']:
        if any(part in skip_parts for part in Path(d['doc']).parts):
            continue
        issues.append({'doc': d['doc'], 'issue': d['issue'], 'detail': f"line {d['line']}: {d['target']}"})
    return {
        'ok': not issues,
        'checked_docs': checked,
        'index_present': index_path.is_file(),
        'drift_count': result['doc_drift']['total'],
        'issue_count': len(issues),
        'issues': issues,
    }


def render(result, fmt):
    if fmt == 'markdown':
        return render_markdown(result)
    return json.dumps(result, indent=2, sort_keys=True) + '\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True, help='Project root to scan (read-only)')
    parser.add_argument('--format', choices=('json', 'markdown'), default='json')
    parser.add_argument('--max-files', type=int, default=MAX_FILES,
                        help=f'Maximum number of files to scan (default {MAX_FILES})')
    parser.add_argument('--check-docs', action='store_true',
                        help='Lint docs/ against Stip\'s Human+Agent Engineering Docs Standard (0 LLM tokens)')
    parser.add_argument('--strict', action='store_true',
                        help='With --check-docs, exit with status 1 if any doc issue or drift is found')
    args = parser.parse_args()
    if args.max_files < 1:
        raise ValueError('--max-files must be at least 1.')
    if args.check_docs:
        report = check_docs_standard(Path(args.root), args.max_files)
        sys.stdout.buffer.write((json.dumps(report, indent=2, sort_keys=True) + '\n').encode('utf-8', 'replace'))
        if args.strict and not report['ok']:
            raise SystemExit(1)
        return
    text = render(scan(Path(args.root), args.max_files), args.format)
    sys.stdout.buffer.write(text.encode('utf-8', 'replace'))


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as exc:
        print(json.dumps({'error': str(exc)}), file=sys.stderr)
        raise SystemExit(1)

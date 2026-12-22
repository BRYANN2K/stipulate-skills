#!/usr/bin/env python3
"""Check the packaged skills: the registry, their metadata, the engine copies and stip-define's templates."""
import json
from pathlib import Path
import re
import sys

import build_skills

ROOT = Path(__file__).resolve().parents[1]
DEFINE_TEMPLATES = ('PRODUCT.md', 'DESIGN.md', 'ARCHITECTURE.md')  # stip-define offers them for the project inputs


def main():
    stale = build_skills.check_generated()
    if stale:
        raise ValueError('Stale generated files, run scripts/build_skills.py: ' + ', '.join(stale))
    registry = json.loads((ROOT/'skill-registry.json').read_text())
    names, expected = [r['name'] for r in registry['skills']], sorted(build_skills.SKILLS)
    if sorted(names) != expected:
        raise ValueError(f'skill-registry.json lists {names}, not {expected}')
    packaged = sorted(p.parent.name for p in (ROOT/'skills').glob('*/SKILL.md'))
    if packaged != expected:
        raise ValueError(f'skills/ holds {packaged}, not {expected}')
    for record in registry['skills']:
        folder = ROOT/record['path']
        text = (folder/'SKILL.md').read_text()
        if not text.startswith('---\n'):
            raise ValueError(f'Missing frontmatter: {folder}')
        front = text.split('---', 2)[1]
        for field in ('name', 'description', 'license'):
            if not re.search(r'^' + field + r':\s*\S', front, re.M):
                raise ValueError(f'Missing {field}: {folder}')
        if f"name: {record['name']}\n" not in front:
            raise ValueError(f'The name does not match the registry: {folder}')
        if f'version: "{registry["version"]}"' not in front:
            raise ValueError(f'The version does not match the registry ({registry["version"]}): {folder}')
    missing = [n for n in DEFINE_TEMPLATES if not (ROOT/'skills/stip-define/assets'/n).is_file()]
    if missing:
        raise ValueError('Missing stip-define template: ' + ', '.join('skills/stip-define/assets/' + n for n in missing))
    print('PASS: two skills, their metadata, the engine copies and the stip-define templates. This does not test what the skills make an agent do.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, KeyError) as e:
        print(str(e), file=sys.stderr)
        sys.exit(1)

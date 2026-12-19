#!/usr/bin/env python3
"""Validate packaging, names, portable runtime copies and registry coverage."""
import build_skills
import json
from pathlib import Path
import re
import sys
ROOT=Path(__file__).resolve().parents[1]
EXPECTED={'stip-bootstrap','stip-explore','stip-validate','stip-apply','stip-check','stip-docs','stip-archive'}
DEFINE_TEMPLATES=('PRODUCT.md','DESIGN.md','ARCHITECTURE.md')  # stip-define offers them for the project inputs
def main():
    if build_skills.check_generated():raise ValueError('Stale generated files; run scripts/build_skills.py')
    records=json.loads((ROOT/'skill-registry.json').read_text())['skills']
    names=[r['name'] for r in records]
    if len(names)!=len(set(names)) or set(names)!=EXPECTED:raise ValueError('Core command registry mismatch')
    canonical=(ROOT/'scripts/workflow.py').read_bytes()
    for record in records:
        folder=ROOT/record['path'];text=(folder/'SKILL.md').read_text()
        if not text.startswith('---\n'):raise ValueError(f'Missing frontmatter: {folder}')
        front=text.split('---',2)[1]
        for field in ('name','description','license'):
            if not re.search(r'^'+field+r':\s*\S',front,re.M):raise ValueError(f'Missing {field}: {folder}')
        if f"name: {record['name']}\n" not in front:raise ValueError('Name does not match registry')
        if (folder/'scripts/workflow.py').read_bytes()!=canonical:raise ValueError('Stale runtime copy; run scripts/build_skills.py')
    preview=json.loads((ROOT/'skill-registry.json').read_text()).get('preview',[])
    if {r['name'] for r in preview}!=build_skills.STIP3:raise ValueError('Stip 3 preview registry mismatch')
    engine=(ROOT/'scripts/stip.py').read_bytes()
    monitor=(ROOT/'scripts/stip_tui.py').read_bytes()
    for record in preview:
        folder=ROOT/record['path'];front=(folder/'SKILL.md').read_text().split('---',2)[1]
        for field in ('name','description','license'):
            if not re.search(r'^'+field+r':\s*\S',front,re.M):raise ValueError(f'Missing {field}: {folder}')
        if f"name: {record['name']}\n" not in front:raise ValueError('Name does not match registry')
        if (folder/'scripts/stip.py').read_bytes()!=engine:raise ValueError('Stale Stip 3 engine copy; run scripts/build_skills.py')
        if (folder/'scripts/stip_tui.py').read_bytes()!=monitor:raise ValueError('Stale Stip 3 monitor copy; run scripts/build_skills.py')
    missing=[n for n in DEFINE_TEMPLATES if not (ROOT/'skills/stip-define/assets'/n).is_file()]
    if missing:raise ValueError('Missing stip-define template: '+', '.join('skills/stip-define/assets/'+n for n in missing))
    print('PASS: seven core interfaces, two Stip 3 preview skills, the stip-define templates, metadata and packaged runtimes. This is not behavioral certification.')
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError) as e:print(str(e),file=sys.stderr);sys.exit(1)

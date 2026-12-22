#!/usr/bin/env python3
"""Copy the engine and its monitor into each skill, and into this repository's own .stip/."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ('stip-define', 'stip-build')
ENGINE = ('stip.py', 'stip_tui.py')


def generated_files():
    """Each generated file, with the canonical file it copies."""
    result = {ROOT/'skills'/skill/'scripts'/name: ROOT/'scripts'/name for skill in SKILLS for name in ENGINE}
    # This repository builds Stip with Stip: keep its installed engine in step with scripts/.
    # Only when .stip/ exists; projects using Stip install the engine with `stip.py init`.
    installed = ROOT/'.stip'
    if installed.is_dir():
        result.update({installed/name: ROOT/'scripts'/name for name in ENGINE})
    return result


def check_generated():
    return [str(p.relative_to(ROOT)) for p, source in generated_files().items()
            if p.is_symlink() or not p.is_file() or p.read_bytes() != source.read_bytes()]


def main():
    if '--check' not in sys.argv:
        for destination, source in generated_files().items():
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read_bytes())
    errors = check_generated()
    if errors:
        print('Stale generated files: ' + ', '.join(errors) + '. Run scripts/build_skills.py', file=sys.stderr)
        raise SystemExit(1)
    print('The engine and the monitor match scripts/ in both skills' + (' and in .stip/.' if (ROOT/'.stip').is_dir() else '.'))


if __name__ == '__main__':
    main()

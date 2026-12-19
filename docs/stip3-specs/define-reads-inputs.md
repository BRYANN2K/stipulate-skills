# define-reads-inputs: stip-define starts from the tech lead's project files

Status: draft, waiting for the tech lead's approval. Tests: `tests/test_stip3_define_inputs.py` (they fail today).

## Why

The tech lead hands the team four files before any build: `PRODUCT.md`, `DESIGN.md`, `ARCHITECTURE.md` and `AGENTS.md`. Today `stip-define` reads none of them. Its challenge rounds start from a blank page, and the specs it writes cite nothing. So the engine has nothing to pass to the builders and nothing to lock (see `project-inputs`).

## Scope

- **Templates** for the three new files ship in `skills/stip-define/assets/`.
  - `DESIGN.md` follows the design.md format that DesignAgent exports from Figma: tokens in a YAML frontmatter, then its sections in their order. It adds the sections Stip needs: screens with their states, voice and tone, accessibility.
- **`stip-define` reads the project inputs** before the first challenge round. When one is missing, it offers to write it with the tech lead from its template. It never writes one alone, because that work is the tech lead's.
- **The challenge rounds attack the gaps** in those files: a screen without its error state, a journey without a success signal, a contradiction between two files.
- **Each spec cites its sources** in the `inputs` field of `spec.json`, as `FILE#anchor`. It never owns a project input in `files` or `docs`.
- **`scripts/validate_skills.py`** checks that the templates are shipped.

## Out of scope

- The engine side (hashes, prompts, lock, freshness): that is the spec `project-inputs`.
- Generating these files from code or from Figma.
- Templates in other languages.

## Acceptance criteria (EARS)

- AC-1: The `stip-define` skill shall ship `assets/PRODUCT.md`, `assets/DESIGN.md` and `assets/ARCHITECTURE.md`, and `scripts/validate_skills.py` shall fail when one of them is missing.
- AC-2: The `DESIGN.md` template shall open with a YAML frontmatter holding `colors`, `typography`, `spacing`, `rounded` and `components`. Then come the design.md sections in their order (Overview, Colors, Typography, Layout, Elevation & Depth, Shapes, Components, Do's and Don'ts), and after them Screens, Voice and tone, and Accessibility.
- AC-3: Each template shall say when it is ready, and shall give each item a spec can cite (journey, screen, decision) its own heading.
- AC-4: The `stip-define` skill shall tell the agent:
  - to read `PRODUCT.md`, `DESIGN.md`, `ARCHITECTURE.md` and `AGENTS.md` before the first round;
  - to offer the matching template for a missing file, and never to write one alone;
  - to cite in `spec.json` `inputs` the sections each spec relies on;
  - never to list a project input in `files` or `docs`.

Checked by a lab run, not by a test: the challenge rounds name the gaps they find in the project inputs.

## Builders' latitude

- **Decide alone**: the wording of the skill and the templates, and the guidance comments.
- **Park**: renaming a template, removing a section listed in AC-2, or a template for another file.

## Risks and rollback

- **The skill grows longer.** Keep the new part short: the procedure is the skill's job, the templates hold the detail.
- **Rollback**: revert the merge.

## Spec data

- Depends on: nothing. It builds in parallel with `project-inputs`, and they share no files.
- Owns:
  - `skills/stip-define/SKILL.md`;
  - `skills/stip-define/assets/`;
  - `scripts/validate_skills.py`.
- Locked acceptance tests: `tests/test_stip3_define_inputs.py`.
- Risk: low.

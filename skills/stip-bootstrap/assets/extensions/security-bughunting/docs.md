# security-bughunting — docs

## Readers and their needs

- **Maintainers & reviewers:** Short report per finding—title, steps, expected vs. actual, impact, root cause, fix, regression test name (keeps guard traceable), variants searched.
- **Anyone relying on the hunt:** Scope statement—routes, roles, classes, fixtures attacked and omitted—so a hunt isn't misread as a guarantee.
- **Future hunters:** Discovered root-cause patterns (variant-search seeds) and guarding Semgrep/CodeQL rule names.
- **Outside researchers:** Disclosure channel (`security-engineering`); treat reports as variant-analysis seeds and retest post-fix.
- **Users:** Release note stating a security issue was fixed and its practical impact, without reproduction steps exposing unpatched installs.

Keep unfixed reproductions private until the fix ships—public docs are read by attackers too.

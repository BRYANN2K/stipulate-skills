# security-bughunting — docs

## Readers and their needs

- **Maintainers and reviewers** need one short report per finding: title, steps, expected versus actual, impact, root cause, fix, the name of the regression test, and the variants searched. The test name lets them find the guard that keeps the class fixed.
- **Anyone relying on the hunt** needs its scope: which routes, roles and classes were attacked, on which fixtures, and which were left out. Writing the scope down keeps a hunt from being read as a guarantee.
- **Future hunters** need the root-cause patterns found, because each one is a seed for the next variant search. If a Semgrep or CodeQL rule now guards a pattern, name it.
- **Outside researchers** report through the disclosure channel that `security-engineering` sets up. Treat each report as a seed for variant analysis, and retest after the fix.
- **Users** need a release note that a security issue was fixed, with its practical effect, and without the steps that would let someone reproduce it on an unpatched install.

Keep the reproduction of an unfixed finding in a private place until the fix ships, because public documentation is read by attackers too.

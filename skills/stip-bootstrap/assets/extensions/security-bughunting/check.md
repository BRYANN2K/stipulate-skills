# security-bughunting — check

## Review lens

Inspect the surface map first—every new/changed entry point, identity check, and sink—then confirm each claim was attacked, not asserted. Good work adds second-account, sibling-route, concurrency tests, a regression test seen failing pre-fix, and a recorded variant search.

## Observations that count as evidence

- Automated test refusing second ordinary account, lower role, anonymous caller with zero leaked fields.
- Hostile input per sink inert: queries treat as data, markup escapes, paths stay in allowed dirs, internal fetches fail.
- Concurrent burst on each limited resource keeping counts exact.
- Regression test red on vulnerable commit, green post-fix.
- Prod bundle/source-map scan clean of secrets + direct public-key API/DB call refused by server rules.
- Recorded variant search: pattern, scope, findings.
- **Does NOT count:** Clean scanners alone, hidden buttons, unexecuted hypotheses, tests never failing.

## Failure path to exercise

Neighbours of authorized paths break most often: owner's route is checked while another user's ID, older API version, export, GraphQL resolver, or direct DB call isn't. Re-run two-account tests across sibling routes and burst every limit concurrently.

## Candidate criteria

- Routes touching `<object>` refuse second ordinary account and anonymous caller without leaking fields.
- `<restricted function>` refuses direct calls from lower roles.
- Writable `<object>` fields follow an allow-list (`role`, `owner`, `price` fail/ignored).
- Inputs to `<sink>` use safe API/allow-list; hostile-input test stays inert.
- `<limited resource>` holds limit under concurrent burst.
- Prod build has zero secret keys; public keys bounded by server rules (direct call confirmed).
- Fixed findings have regression tests failing pre-fix, passing post-fix on authorized fixtures.
- Findings record variant-search pattern and result.

## Limits

Hunts prove only what was tried, never bug absence. Prod config stays `unverified` without owner authorization, third-party systems stay `unverified` outside rules of engagement, unrun hypotheses stay hypotheses, uncovered classes are named.

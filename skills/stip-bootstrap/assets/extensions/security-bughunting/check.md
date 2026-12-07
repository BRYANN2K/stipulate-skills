# security-bughunting — check

## Review lens

Look first at the surface map: every new or changed entry point, with its identity check and its sinks. Then look at the claims, and ask whether each one was attacked or only asserted. Acceptable work refuses the obvious paths. Good work also has second-account, sibling-route and concurrency tests, a regression test for each finding that was seen failing first, and a recorded variant search.

## Observations that count as evidence

- An automated test in which a second ordinary account, a lower role and an anonymous caller are refused, and the response body leaks nothing about the object.
- A hostile value per sink rendered inert: the query treats it as data, the markup is escaped, the path stays inside the allowed directory, the fetch to an internal address is refused.
- A concurrent burst on a limited resource that leaves the count correct.
- A regression test that is red on the vulnerable commit and green after the fix.
- A search of the production build and source maps that finds no secret key, and a direct API call with only the public key refused by server rules.
- A recorded variant search: the pattern, where it was searched and what it found.

These do not count on their own: a scanner that finished clean, which is evidence about what it scanned and nothing more; a UI that hides a button; a hypothesis that was never run; a test that was written but never seen failing.

## The failure path to exercise

The usual break is a neighbour of the authorized path. The owner's request works and is checked, while another user's id, an older API version, an export, a GraphQL resolver or a direct database call is not. Repeat the two-account test across every sibling route from the surface map, and fire a concurrent burst at each limit.

## Candidate criteria

Shapes the contract can adopt as `AC-n`, with the placeholders filled from the change:

- For each route that reads or changes `<object>`, a second ordinary account and an anonymous caller are refused, and the response leaks no field of the object.
- `<restricted function>` refuses a lower role that calls it directly.
- Writable fields on `<object>` follow an allow-list; a request that sets `role`, `owner` or `price` is refused or has no effect.
- Each input that reaches `<sink>` goes through the sink's safe API or an allow-list, and a hostile-input test stays inert.
- `<limited resource>` keeps its limit under a concurrent burst.
- The production build contains no secret key, and every public key is backed by server rules that a direct call confirms.
- Each fixed finding has a regression test that failed before the fix and passes after it, on an authorized fixture.
- Each finding records the variant search, with the pattern and the result.

## Limits

A hunt shows what was tried, not the absence of vulnerabilities. Deployed configuration stays `unverified` without the user's authorization to check their own production. Behaviour inside third-party systems, which are outside the rules of engagement, stays `unverified` with that reason. Hypotheses that were not run stay labelled as hypotheses, and classes that were not covered are named as such.

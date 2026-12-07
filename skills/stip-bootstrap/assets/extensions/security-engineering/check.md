# security-engineering — check

## Review lens

Look first at the sketch: does it match the code as built, with every new route, store and outbound call on it? Then follow each ranked threat to its decision, and each mitigation to a test. Acceptable work has controls in place. Good work routes them through the project's default path, so the next feature inherits them, and names an owner and a review date for every accepted risk.

## Observations that count as evidence

- A test that goes red when the mitigation is removed and green when it is restored.
- A request from a second ordinary user and from an anonymous caller refused on the interface actually exposed, with the project's refusal status.
- A burst against login, one-time codes, signup, SMS or AI endpoints that trips the limit, and the spending cap visible at the provider.
- A search of the built client bundle, source maps, image layers and logs that finds no secret, with each secret's source and rotation path named.
- Lockfile entries that resolve to the intended packages at pinned versions or digests, and a dependency audit run on the current commit.
- The deployable artifact's provenance or signature verified, linking it to its commit and to the checks that ran on it.
- A forced failure of the identity provider or policy lookup that denies access and returns no stack trace, query or secret.

These do not count on their own: a scan or pentest report on another commit, a Scorecard or vendor score, a policy document, a mitigation listed in the threat model without a test, and a test that was never seen failing. Read them as signals that point where to look.

## The failure path to exercise

This domain usually breaks on a sibling path. The control sits on the main route but not on the export, the old API version, the admin tool, the background job or the direct database client holding the public key. Take every path to the asset from the sketch and call each one as an unauthorized principal. Then make a dependency of the decision fail, such as the identity provider or the policy store, and watch whether access opens.

## Candidate criteria

Shapes the contract can adopt as `AC-n`, with the placeholders filled from the change:

- Requests to `<resource>` from an anonymous caller or a second ordinary user are refused, shown by an automated test on the exposed interface.
- When `<dependency>` fails, `<operation>` denies access and returns no internal detail.
- `<secret>` is absent from the repository, the client bundle, build artifacts and logs; its source and rotation procedure are documented.
- A leaked `<secret>` is revoked at the provider and replaced, confirmed by a refused call that uses the old value.
- New dependencies resolve to the intended packages at lockfile-pinned versions or digests; blocking advisories are fixed, or the residual risk is accepted with an owner and a review date.
- `<costly endpoint>` enforces a per-actor limit that a burst test trips, and its provider has a spending cap with an alert.
- The released artifact is traceable to its commit and to the security checks that ran on it.
- Authentication failures, authorization denials and privilege changes are logged with who, what and when, without credentials.

## Limits

An agent alone cannot observe production configuration it has no access to, provider consoles such as IAM policies and spending caps without credentials, real attack traffic, whether a leaked key was used before rotation, or an independent review. Those criteria stay `unverified` with the reason. With the user's authorization for their own production system, a non-destructive check of the deployed settings can close part of the gap.

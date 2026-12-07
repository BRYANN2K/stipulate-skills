# security-engineering — docs

## Readers and their needs

- **Maintainers** need the threat model of the slice: the sketch, the ranked threats and the decision for each. Keep it next to the code it describes, so the next change updates it instead of starting over. List residual risks with their owner and review date.
- **Whoever is on call** needs a rotation runbook: which secret, where it is stored, what uses it, who can rotate it, the steps, and how to confirm that the old value is refused. Add what to do when a dependency advisory lands, and where security events and alerts arrive.
- **Security reviewers** need the controls the change relies on and the evidence for each. When the team uses OWASP ASVS, cite the versioned requirement identifiers, because unversioned ones drift between releases.
- **Outside researchers** need a way to report what they find. A `/.well-known/security.txt` (RFC 9116) with a contact and a policy link gives them one.
- **Users** need security-relevant behaviour changes in plain words in the release notes: sessions signed out, new limits, a new second factor. Leave out the detail that would help an attacker.

Keep reproduction details of an unfixed weakness in a private place until the fix ships, because public documentation is read by attackers too. Duties toward people after a breach belong to `privacy-engineering`; the incident process itself belongs to `sre-operations`.

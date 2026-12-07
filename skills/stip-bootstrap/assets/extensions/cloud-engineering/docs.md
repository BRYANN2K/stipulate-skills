# cloud-engineering — docs

## Readers and their needs

- **Operators:** an architecture diagram that matches the observed inventory, and short procedures with exact commands: how to restore (expected duration and the query that proves it worked), how to rotate a secret, how to rebuild an environment from code, how to tear one down.
- **The cost owner:** what the system costs at the expected load, the budget, where alerts go, what scales automatically and what caps it.
- **Developers:** how to get non-production access, which configuration and secrets exist (names and stores; the values stay in the store), and how environments differ.
- **The ship step:** the target environment, the resources it needs, and the human-only steps (account, billing, domain, DNS, OAuth registrations) with how to verify each one.
- **Future maintainers:** a decision record for each one-way door, such as provider, region, data location, a managed service choice, or the RTO and RPO, with the cost of reversing it.

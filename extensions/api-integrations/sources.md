# api-integrations — sources

Accessed 2026-12-06 unless noted. The phase files are Stip's synthesis of these sources, which do not endorse it.

- [Designing robust and predictable APIs with idempotency](https://stripe.com/blog/idempotency) — Brandur Leach, Stripe. The three failure points of a call, idempotency keys, jitter.
- [APIs as infrastructure: future-proofing Stripe with versioning](https://stripe.com/blog/api-versioning) — Brandur Leach, Stripe. Version pinning, breaking versus additive changes.
- [Receive Stripe events in your webhook endpoint](https://docs.stripe.com/webhooks) — Stripe. Duplicates, ordering, raw-body verification, timestamp tolerance, retry horizon, secret rolling.
- [Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) — Malcolm Featonby, Amazon Builders' Library. Equivalent responses and mismatch errors.
- [The Idempotency-Key HTTP Header Field](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/) — IETF httpapi working group, Internet-Draft. Key reuse, conflicts and expiry.
- [HTTP Semantics, RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) — IETF. Safe and idempotent methods. Accessed 2026-09-07.
- [Problem Details for HTTP APIs, RFC 9457](https://www.rfc-editor.org/rfc/rfc9457.html) and [Additional HTTP Status Codes, RFC 6585](https://www.rfc-editor.org/rfc/rfc6585.html) — IETF. Error format, 429 and `Retry-After`.
- [Maintaining Robust Protocols, RFC 9413](https://www.rfc-editor.org/rfc/rfc9413.html) — Thomson and Schinazi, IAB. Limits of tolerance toward malformed input.
- [AIP-180 Backwards compatibility](https://google.aip.dev/180) and [AIP-158 Pagination](https://google.aip.dev/158) — Google API Improvement Proposals. Compatibility types, pagination from the first version.
- [Considerations for Service Design](https://github.com/microsoft/api-guidelines/blob/vNext/azure/ConsiderationsForServiceDesign.md) — Microsoft Azure API Stewardship Board. Extensible enums, ETags, long-running operations.
- [Hyrum's Law](https://www.hyrumslaw.com/) — Hyrum Wright.
- [Tolerant Reader](https://martinfowler.com/bliki/TolerantReader.html) — Martin Fowler. [Consumer-Driven Contracts](https://martinfowler.com/articles/consumerDrivenContracts.html) — Ian Robinson.
- [Standard Webhooks specification](https://github.com/standard-webhooks/standard-webhooks/blob/main/spec/standard-webhooks.md) — Standard Webhooks community. Signature headers, retries, rotation.
- [Anti-corruption Layer pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/anti-corruption-layer) — Azure Architecture Center, after Eric Evans.
- [OAuth 2.0 Security Best Current Practice, RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) — IETF. Delegated access to a provider on a user's behalf. Accessed 2026-09-07.

The writing approach adapts Matt Pocock's `writing-for-agents` skill from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT).

## The trade's words

- **Safe / idempotent method**: one that changes nothing, or one whose repetition has the same effect as a single call (RFC 9110).
- **Idempotency key**: a client-chosen header value that lets the provider return the first result on a retry.
- **Problem Details**: the `application/problem+json` error format of RFC 9457.
- **Hyrum's law**: with enough users, every observable behaviour is depended on.
- **Tolerant reader**: a consumer that reads only the fields it needs and ignores the rest.
- **Anti-corruption layer**: a translation boundary that keeps a foreign model out of the domain.
- **Consumer-driven contract**: the consumer's expectations, run as tests against the provider.
- **Cursor pagination**: an opaque token pointing after the last item seen, stable under writes.
- **Replay attack**: resending a captured valid request, blocked by a signed timestamp and event deduplication.
- **Thin event**: a webhook carrying identifiers only, after which the consumer fetches current state.
- **Seam**: the place where the integration can be tested in isolation, here the adapter's interface.

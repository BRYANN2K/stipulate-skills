# backend-engineering — sources

Accessed 2026-12-06. The phase files are Stip's synthesis of these sources, which do not endorse it.

- [Timeouts, retries, and backoff with jitter](https://builder.aws.com/content/3EumjoZascWd1oZiEgL8ORlv3qE/timeouts-retries-and-backoff-with-jitter) — Marc Brooker, Amazon Builders' Library. Timeouts from latency percentiles, one retry layer, retry budgets, jitter.
- [Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) — Malcolm Featonby, Amazon Builders' Library. Request tokens recorded atomically with the mutation, equivalent replies.
- [Using load shedding to avoid overload](https://builder.aws.com/content/3Eun1EEyX6p2e3VYNyRLSJzLuMV/using-load-shedding-to-avoid-overload) — David Yanacek, Amazon Builders' Library. Goodput, bounded queues, testing past the breaking point.
- [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) — Google SRE book. Retry budgets, deadline propagation, health-check separation.
- [Transactional outbox](https://microservices.io/patterns/data/transactional-outbox.html) — Chris Richardson. Dual writes, the relay, idempotent consumers.
- [Implementing Stripe-like Idempotency Keys in Postgres](https://brandur.org/idempotency-keys) — Brandur Leach. Atomic phases, recovery points, foreign state mutations.
- [How to do distributed locking](https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html) — Martin Kleppmann. Efficiency versus correctness locks, fencing tokens.
- [Parse, don't validate](https://lexi-lambda.github.io/blog/2019/11/05/parse-don-t-validate/) — Alexis King. Parsing once at the boundary.
- [API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization) — OWASP API Security Top 10. Per-object checks and their tests.
- [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — Kubernetes. Keeping dependencies out of liveness.
- [Disposability](https://12factor.net/disposability) — The Twelve-Factor App. Graceful SIGTERM shutdown, reentrant jobs.
- [At-least-once delivery](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues-at-least-once-delivery.html) — Amazon SQS. Duplicates by design.
- [The RED Method](https://grafana.com/blog/2018/08/02/the-red-method-how-to-instrument-your-services/) — Tom Wilkie, via Grafana Labs. Rate, errors and duration per service.
- [Release It!, second edition](https://pragprog.com/titles/mnee2/release-it-second-edition/) — Michael Nygard. Names of stability patterns.

The writing approach adapts Matt Pocock's `writing-for-agents` skill from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT).

## The trade's words

- **Idempotency key**: a client-chosen ID that lets the server return the first result when a request is retried.
- **At-least-once delivery**: the queue may deliver a message again, so a consumer makes the second delivery change nothing.
- **Transactional outbox**: events written in the same transaction as the state change, then published by a relay.
- **Exponential backoff with jitter**: growing, randomised delays between retries, so clients do not retry in lockstep.
- **Retry budget**: a cap on the share of traffic that may be retries.
- **Load shedding**: refusing excess work early so accepted work stays fast.
- **Optimistic concurrency**: a write conditional on a version or ETag, which fails with a conflict instead of overwriting.
- **BOLA / IDOR**: broken object-level authorization, reaching another user's object by changing its ID.
- **Trust boundary**: the line where data from a less trusted source enters code that assumes it is valid.
- **Parse, don't validate**: one conversion at the boundary into types that cannot represent invalid input.

# UPAPS 0.1 draft wire specification

A request has exactly four fields:
```json
{"version":"0.1","id":"req-1","operation":"journey.plan","payload":{"goal":"Example journey","budget_minor":5000,"currency":"INR","steps":["review","confirm"]}}
```
A successful reply has version, the same id and a result object. Implementations MUST reject unknown versions, operations and fields; validate payloads and enforce authorization independent of envelope contents. The draft uses integer minor units and a three-letter currency label. Timestamps are Unix seconds. Operator-only operations MUST use identity established independently of the model or request. The bundled schema validates shape, while the runtime enforces constraints involving stored state and time.

Writes MUST be atomic with command acknowledgement. Within the reference store, identical owner/role/id mutation retries return the previous response; changed payloads using the same ID fail. Read requests are not cached. No network transport or external execution semantics are specified.

| ID | Domain | Operations | Reference behavior / limitation |
|---|---|---|---|
| 01 | Journey | journey.plan | Store goal, ordered steps and budget |
| 02 | Trust | trust.register/check | Operator-supplied local fixture, not identity proof |
| 03 | Consent | consent.grant/revoke | Scoped time-bounded local consent |
| 04 | Lifecycle | transaction.propose/approve/complete/cancel | Budget reservation and simulated receipt with human decisions; no actual refund/payment |
| 05 | Negotiation | negotiation.compare | Deterministic ranking of supplied offers, no outbound negotiation |
| 06 | Preferences | preference.set/get | Owner-scoped local values, no cross-company transfer |
| 07 | Outcome | outcome.verify | Check local simulated completion, not independent proof |
| 08 | Subscriptions | subscription.track/cancel | Track renewal and local cancellation marker |
| 09 | Collaboration | collaboration.assign/finish | Local task records; no external delegation |
| 10 | Feedback | feedback.record | Record explicit operator rating and comment |
| 11 | Safety | safety.check | Fail-closed local service and consent check |
| 12 | Observability | observability.summary | Aggregate successful operation counts |
| 13 | Memory | memory.put/get/delete | Owner-local expiring value records |
| 14 | Recovery | recovery.review | Non-executing recovery recommendation |
| 15 | Improvement | improvement.propose/review | Candidate scores and operator review; no self-modification or deployment |

See request.schema.json for each operation's required fields. Mutation results represent local acknowledgements only. Implementation errors are local exceptions in this version. A production revision must define interoperable error codes, authentication/transport profiles, capability negotiation, retention and cross-service semantics separately.

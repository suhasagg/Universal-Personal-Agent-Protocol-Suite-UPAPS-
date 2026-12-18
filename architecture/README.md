# Reference architecture and production roadmap

## Data flow

```mermaid
flowchart TD
  U[Human operator] --> L[Local application]
  A[Agent plan or fixture] --> L
  L --> P[Authenticated principal supplied by host]
  P --> V[Envelope validation and role check]
  V --> E[Deterministic protocol engine]
  E --> D[(SQLite records, command receipts, event counts)]
  E --> R[Local result]
  R --> L
```

No component sends network requests, executes arbitrary code, connects to consumer accounts or issues payments. The caller is responsible for establishing the principal outside the message envelope. The sample process intentionally has direct access to both roles and must not be exposed as a service.

## Boundaries and persistence

- Scope data by owner. Each mutation runs under a SQLite transaction. A unique owner/role/request ID binds a mutation to a request fingerprint and its result. Retrying the same mutation returns the original acknowledgement; a conflicting request is rejected.
- Read operations run fresh, including consent and memory expiry checks. An acknowledgement of earlier actions is not evidence that permission is still valid.
- Transaction proposals reserve integer minor-unit budget; cancellation releases it. Completion retains that reservation as simulated spend. No currency conversion is attempted.
- Trust is an explicitly registered fixture, not verified identity, reputation, or service attestation. An operator grants bounded consent to a service/action pair. Expiration and revocation are checked again at approval and completion.
- Local transaction state advances through proposal, operator approval and simulated receipt. Recovery gives review guidance only; no background retries or real compensation are performed.
- The engine uses parameterized SQL and operation allowlists. Its event counters exclude payloads. SQLite records and stored mutation fingerprints are not encrypted; request acknowledgements have no automatic retention policy. Memory expiry removes the current record on read, not backups. Use synthetic data only.

## Evolution toward a distributed deployment

| Area | Current reference | Production design target |
|---|---|---|
| Workflow | local transactions | Durable Temporal workflows; explicit user approval activities |
| Data | SQLite | PostgreSQL tenant-scoped schema, migrations and isolation tests |
| Event bus | local counters | Kafka transactional outbox with consumer deduplication |
| Governance | local role and consent checks | verified identity, scoped OAuth, independent policy evaluation |
| Agents | deterministic fixture plans | LangGraph planning limited to proposals; no authority to approve |
| Analytics | operation counts | aggregate, consented ClickHouse analytics; OpenTelemetry traces |
| Memory | local expiring records | encrypted stores, deletion contracts and user portability |
| Gateway | in-process call | authenticated transport, schema validation, limits, version negotiation |
| Integration | documented boundaries | provider-specific supported APIs and conformance suites |
| Deployment | Python CLI | independently tested container/Kubernetes release with secret management |

## Failure semantics

Invalid envelopes, unauthorized operations, missing records and invalid state transitions raise ProtocolError; mutations roll back. SQLite operational errors need handling by the embedding application. An external side effect is never automatically inferred from a successful local simulation. The demo models two steps per journey; it does not establish provider-level atomicity or exactly-once effects.

## Scaling and verification plan

Partition future workload by owner and journey. Measure p95/p99 latency, durable queue delay, stale approval rates, budget invariant violations, and duplicate effects under retries. Validate multi-worker concurrency, outbox delivery, backup restore, retention enforcement, access control and external-provider contract behavior before production readiness claims. No distributed benchmark or deployed service is claimed.

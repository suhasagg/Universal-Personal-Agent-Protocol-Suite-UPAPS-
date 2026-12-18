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

The original journey core does not send network requests, execute arbitrary code, connect to consumer accounts or issue payments. Version 0.2 adds separately invoked operator interoperability adapters with limited draft/metadata functions; the workflow engine cannot invoke these. The caller is responsible for establishing the principal outside the message envelope. The sample process intentionally has direct access to both roles and must not be exposed as a service.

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
| Event bus | local counters plus separate PostgreSQL/SQLite aggregate event queue | Kafka transactional outbox with consumer deduplication for journey state |
| Governance | local role and consent checks | verified identity, scoped OAuth, independent policy evaluation |
| Agents | deterministic fixture plans | LangGraph planning limited to proposals; no authority to approve |
| Analytics | aggregate queue, metrics API and dashboard | aggregate, consented ClickHouse analytics; OpenTelemetry traces |
| Memory | local expiring records | encrypted stores, deletion contracts and user portability |
| Gateway | in-process call | authenticated transport, schema validation, limits, version negotiation |
| Integration | bounded draft and discovery adapters, offline claim review | provider-specific authenticated lifecycle APIs and conformance suites |
| Deployment | Python CLI, Dockerfile, Compose and Kubernetes templates | validated production release with secret management |

## Failure semantics

Invalid envelopes, unauthorized operations, missing records and invalid state transitions raise ProtocolError; mutations roll back. SQLite operational errors need handling by the embedding application. An external side effect is never automatically inferred from a successful local simulation. The demo models two steps per journey; it does not establish provider-level atomicity or exactly-once effects.

## Scaling and verification plan

Partition future workload by owner and journey. Measure p95/p99 latency, durable queue delay, stale approval rates, budget invariant violations, and duplicate effects under retries. Validate multi-worker concurrency, outbox delivery, backup restore, retention enforcement, access control and external-provider contract behavior before production readiness claims. No distributed benchmark or deployed service is claimed.


## 0.2 telemetry extension

```mermaid
flowchart LR
  F[Synthetic journey or observed test attempt] --> I[Typed event ingestion]
  I --> Q[(Durable telemetry queue)]
  W1[Aggregation worker 1] --> Q
  W2[Aggregation worker 2] --> Q
  Q --> M[(Aggregate metric rows)]
  M --> API[Authenticated read API]
  API --> D[Journey dashboard]
```

SQLite local workers serialize updates. PostgreSQL uses transactional row claims with SKIP LOCKED; queue acknowledgement and metric increments commit or roll back together. The dashboard has separate read and ingest tokens and exposes aggregate data only. No operator tokens are shipped and the deployment templates do not open a public endpoint. This pipeline is separate from distributed journey state and is not a claim of exactly-once external effects. See [the deployment guide](../deployment/README.md) and [integration boundary documentation](../integrations/README.md).

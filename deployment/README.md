# Telemetry deployment

The reference ships a typed asynchronous aggregation pipeline with durable event deduplication and a separate read dashboard. It does not distribute the original journey-engine state: that remains SQLite-local. The distributed component is aggregate telemetry.

## Local demonstration

```sh
python -m upaps.telemetry seed
python -m upaps.telemetry drain
```

The default SQLite DSN uses telemetry.db in the current directory. The seed command runs twenty synthetic journeys, emits bounded aggregate operation events with stable fixture IDs and can be replayed without duplication. To observe the queue asynchronously use `python -m upaps.telemetry worker`.

Configure two **different** unpredictable, locally generated tokens (at least 24 characters each) through your environment as `UPAPS_DASHBOARD_READ_TOKEN` and `UPAPS_TELEMETRY_INGEST_TOKEN`. Run `python -m upaps.dashboard` and open http://127.0.0.1:8080. Enter the read token; the page stores it only for the active request, not browser storage. The ingest token is exclusively for the event producer. The default service listens on loopback. Do not reuse those tokens as provider credentials.

## Data plane

A producer can submit a JSON object with exactly these fields to the authenticated `POST /api/events` endpoint: id (unique retry key), operation (allowlisted), outcome (success/rejected/failed), mode (fixture/operator-test), duration_ms (bounded integer). Duplicate event IDs with identical data are accepted without counting twice. Different data with the same ID is rejected.

Authenticated `GET /api/metrics` returns grouped operation counts, outcome and mode, average elapsed time and queue depth. The web dashboard provides a mode filter, totals, operation bars and a data table. No event payloads, prompts, receipts, identity or personal context belong in this data plane. `upaps.instrumentation.execute_observed` records best-effort operator-test attempt metrics around the local engine, not unique transaction counts. A dropped telemetry event never authorizes or retries an action.

Worker batches run in a database transaction. PostgreSQL workers use row locking and SKIP LOCKED to claim different batches; both metric increments and event acknowledgement commit together. Local SQLite workers use BEGIN IMMEDIATE to serialize updates. Processed ID tombstones are currently retained for deduplication and require a production retention policy. Access tokens are instance-wide, not per tenant; there is no public multitenant service.

## Docker Compose topology

The bundled compose.yaml describes PostgreSQL 16, an API/dashboard service bound to host loopback, and a separate worker. Supply a private PostgreSQL password and a URL-encoded DSN (service host postgres, port 5432, database upaps, user upaps), plus the two tokens, through an untracked .env or secret manager. The required variable names are shown in compose.yaml.

From the repository root:

```sh
docker compose -f deployment/compose.yaml up --build -d
docker compose -f deployment/compose.yaml exec worker python -m upaps.telemetry seed
docker compose -f deployment/compose.yaml ps
```

Workers can be scaled with the Compose worker replica option; do not share the HTTP host port across dashboard replicas. PostgreSQL has no published host port. Containers start as an unprivileged user.

## Kubernetes topology

The Kubernetes manifest provides two dashboard replicas, a private ClusterIP service, and two queue workers backed by an independently provisioned PostgreSQL database. Build and push the image to an approved registry, replace the example image reference, create the secret upaps-telemetry-config with keys dsn, read-token and ingest-token using your secret manager, then deploy to an authorized namespace. Use a private TLS ingress or port-forward for development. The manifests intentionally do not expose a public service or embed secrets.

For production, additionally provision restricted DB roles, TLS, network policies, authentication at the gateway, rate limiting, backups, metrics, retention, vulnerability scans, concurrency/load testing and disaster recovery. The provided Docker and Kubernetes definitions are deployment templates; neither topology was run in the current local environment. A CI PostgreSQL contract job is configured but needs a successful CI run before claiming PostgreSQL behavior.

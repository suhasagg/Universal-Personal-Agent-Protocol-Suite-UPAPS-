# Universal Personal Agent Protocol Suite (UPAPS)

Independent experimental draft for personal-agent journey coordination: 15 protocol domains, 26 operation types, a deterministic Python reference runtime, and 20 synthetic industry journeys. Designed to complement, not replace, Poppy, MCP, A2A and AP2.

**Status: 0.2 reference implementation with bounded interoperability adapters and distributed telemetry templates.** No official affiliation with Meta, Sierra, Adobe or other vendors; no claim of live Muse compatibility, production deployment or protocol certification. All service interactions, receipts and operator decisions in the demo are synthetic. AI-assisted implementation and documentation.

## Why this project?

A single consumer goal may involve many service providers. Discovery and communication protocols help an agent establish an interaction; an additional journey layer can track constraints, approvals, status, outcomes and recovery across that journey. UPAPS explores that layer with deterministic, auditable local semantics.

## Quickstart

Python 3.11+; no third-party runtime packages required.

```sh
python -m unittest discover -s tests -v
python -m upaps.demo travel
python -m upaps.demo all
```

The local demo runs twenty named scenarios without contacting any business. Use only synthetic data.

## Protocol coverage

See the [draft specification](specifications/README.md) for all 15 domains, operations, authorization requirements and semantics. The machine-readable [request schema](specifications/request.schema.json) describes the draft wire format. It can be regenerated with `PYTHONPATH=. python specifications/generate.py`.

## System design

See [architecture and roadmap](architecture/README.md) for transaction boundaries, trust/consent semantics and failure behavior. The original journey engine remains SQLite-local. Version 0.2 adds a separate durable metrics queue, PostgreSQL worker backend and deployment templates.

## Interoperability and dashboard (0.2)

- [Provider interfaces](integrations/README.md): Meta Model API draft planning, restricted Poppy discovery, MCP SDK capability listing, A2A card discovery, and AP2 offline claim consistency review. Operator-configured network access is explicit and no external task/payment execution is included.
- [Deployment and dashboard](deployment/README.md): typed event API, worker, aggregate UI, SQLite-local mode and PostgreSQL/Compose/Kubernetes configuration.
- [Adapter tests](tests/test_adapters.py), [telemetry tests](tests/test_telemetry.py): fixture transport contracts, actual in-memory MCP SDK session, queue deduplication and concurrent workers, dashboard authorization and HTTP API, optional dedicated PostgreSQL contract test.

Quick local telemetry:
```sh
python -m upaps.telemetry seed
python -m upaps.telemetry drain
```
Follow the deployment guide to configure separate read and ingest tokens and launch the dashboard.

## Ecosystem and reference applications

- [Integration boundaries](integrations/README.md): Muse, Poppy, MCP, A2A and AP2.
- [Examples](examples/README.md): 20 runnable scenarios with local simulated state.
- [Python API](upaps/engine.py): deterministic mutation and query execution.
- [TypeScript envelope example](sdk/typescript/index.ts) and [Go envelope example](sdk/go/envelope.go): wire-format helpers, not authenticated remote SDKs.
- [Conformance tests](tests/test_engine.py): shape validation, role restrictions, isolation, expiry and revocation, budget reservation, idempotency, outcome verification, recovery, feedback and governed improvement proposals.

## Important limitations

No verified live third-party connection, full Poppy/A2A/AP2 lifecycle integration, OAuth server, live payment processing, automated negotiation, deployed distributed journey execution, GraphRAG or production security certification. The aggregate dashboard was tested locally at the HTTP boundary; PostgreSQL, Compose and Kubernetes were not exercised in this environment. Operator identity is supplied by the trusted embedding application and not established by the reference engine. Demo operator approvals are synthetic; a real product must authenticate real humans independently and never let the model approve its own actions. The reviewed improvement proposal is data only, not an automatic code or model update.

## Roadmap

1. Stabilize and independently review the draft message and state transition semantics.
2. Add cross-language conformance vectors and mutually authenticated transport.
3. Validate the restricted provider adapters on independently authorized live test endpoints and add standards-compliant authenticated lifecycle operations.
4. Validate PostgreSQL deployment in CI and extend durable execution to distributed journey state.
5. Extend aggregate observability with privacy-reviewed instrumentation and retention.
6. Demonstrate supported consumer-facing Muse integration only after provider-specific validation.

Official ecosystem references: [Poppy 1.0](https://sierra.ai/blog/releasing-poppy), [Muse Code SDK](https://github.com/meta-models/muse-code-sdk). Their specifications remain authoritative for their own systems.

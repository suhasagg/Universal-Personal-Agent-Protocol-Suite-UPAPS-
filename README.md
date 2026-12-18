# Universal Personal Agent Protocol Suite (UPAPS)

Independent experimental draft for personal-agent journey coordination: 15 protocol domains, 26 operation types, a deterministic Python reference runtime, and 20 synthetic industry journeys. Designed to complement, not replace, Poppy, MCP, A2A and AP2.

**Status: 0.1 local reference implementation.** No official affiliation with Meta, Sierra, Adobe or other vendors; no claim of live Muse compatibility, production deployment or protocol certification. All service interactions, receipts and operator decisions in the demo are synthetic. AI-assisted implementation and documentation.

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

See [architecture and roadmap](architecture/README.md) for the proposed data flow, transaction boundaries, trust and consent model, idempotency, failure behavior, privacy limitations and production deployment design. The reference uses SQLite and an in-process local client; the proposed distributed architecture is not yet implemented.

## Ecosystem and reference applications

- [Integration boundaries](integrations/README.md): Muse, Poppy, MCP, A2A and AP2.
- [Examples](examples/README.md): 20 runnable scenarios with local simulated state.
- [Python API](upaps/engine.py): deterministic mutation and query execution.
- [TypeScript envelope example](sdk/typescript/index.ts) and [Go envelope example](sdk/go/envelope.go): wire-format helpers, not authenticated remote SDKs.
- [Conformance tests](tests/test_engine.py): shape validation, role restrictions, isolation, expiry and revocation, budget reservation, idempotency, outcome verification, recovery, feedback and governed improvement proposals.

## Important limitations

No external API adapters, OAuth server, live payment processing, automated negotiation, distributed infrastructure, deployed dashboard, GraphRAG or production security certification. Operator identity is supplied by the trusted embedding application and not established by the reference engine. Demo operator approvals are synthetic; a real product must authenticate real humans independently and never let the model approve its own actions. The reviewed improvement proposal is data only, not an automatic code or model update.

## Roadmap

1. Stabilize and independently review the draft message and state transition semantics.
2. Add cross-language conformance vectors and mutually authenticated transport.
3. Build supported provider integrations in consent-controlled test environments.
4. Add durable distributed workflow and tenant isolation, validated by fault-injection testing.
5. Introduce aggregate journey metrics and an operator review dashboard.
6. Demonstrate supported Muse integration only after provider-specific validation.

Official ecosystem references: [Poppy 1.0](https://sierra.ai/blog/releasing-poppy), [Muse Code SDK](https://github.com/meta-models/muse-code-sdk). Their specifications remain authoritative for their own systems.

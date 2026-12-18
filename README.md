# Universal Personal Agent Protocol Suite (UPAPS)

**An independent open protocol design and reference implementation for persistent, consent-governed personal AI agent journeys across digital services.**

UPAPS explores a common journey-management layer for personal AI agents that must coordinate a user's goal, budget, approved capabilities, lifecycle state, outcomes, recovery and learning feedback. It is designed around explicit human authorization and deterministic state transitions rather than granting an AI model unrestricted authority to act.

The project is inspired by the emergence of personal agents such as Meta Muse and interoperability standards including the Personal Agent Protocol (Poppy), Model Context Protocol (MCP), Agent-to-Agent (A2A), and Agent Payments Protocol (AP2). It is an independent project, **not an official Meta, Sierra, Adobe, Google or other vendor specification or product**.

| Project snapshot | Current scope |
|---|---|
| Release | Reference implementation 0.2.0; wire draft 0.1 |
| Protocol domains | 15 independently described domains |
| Request operations | 26 deterministic reference operations |
| Reference applications | 20 synthetic industry journeys; two fixture steps each |
| Primary runtime | Python 3.11+, standard-library journey engine |
| Persistence | SQLite, local owner-scoped records and command acknowledgements |
| Telemetry | SQLite or PostgreSQL queue, aggregation workers, authenticated metrics API |
| Analytics | Responsive, locally served journey intelligence dashboard |
| Interoperability | Bounded, operator-invoked Muse Model API, Poppy, MCP and A2A interfaces; AP2 offline claim review |
| Local verification | 38 passing tests, 1 PostgreSQL contract test skipped in the 0.2 validation environment |
| Distributed deployment | Docker Compose and Kubernetes templates; not deployed or load-tested here |

**Maturity:** this is a runnable reference platform and experimental protocol draft. Every sample business journey, transaction, receipt and approval is synthetic. The provider adapters have appropriate fixture/SDK contract tests but have not been verified against actual authorized external accounts. Native consumer-facing Muse integration, authenticated full-provider lifecycle operations, real payment processing, distributed journey persistence, production-grade identity and distributed fault tolerance remain future work.

AI tools assisted development and documentation. The implementation must undergo independent review and further validation before use with real consumer data, credentials or payments.

## Table of contents

- [1. Motivation and problem statement](#1-motivation-and-problem-statement)
- [2. Core design principles](#2-core-design-principles)
- [3. End-to-end architecture](#3-end-to-end-architecture)
- [4. Protocol catalogue and detailed semantics](#4-protocol-catalogue-and-detailed-semantics)
- [5. Request and response specification](#5-request-and-response-specification)
- [6. Journey lifecycle and transaction consistency](#6-journey-lifecycle-and-transaction-consistency)
- [7. Interoperability with Muse, Poppy, MCP, A2A and AP2](#7-interoperability-with-muse-poppy-mcp-a2a-and-ap2)
- [8. Twenty reference applications and business use cases](#8-twenty-reference-applications-and-business-use-cases)
- [9. Executable reference example](#9-executable-reference-example)
- [10. Analytics and distributed telemetry](#10-analytics-and-distributed-telemetry)
- [11. Technology stack and repository layout](#11-technology-stack-and-repository-layout)
- [12. Getting started and deployment](#12-getting-started-and-deployment)
- [13. Security, privacy and governance](#13-security-privacy-and-governance)
- [14. Failure handling and system reliability](#14-failure-handling-and-system-reliability)
- [15. Scalability and capacity planning](#15-scalability-and-capacity-planning)
- [16. Testing and validation status](#16-testing-and-validation-status)
- [17. Roadmap and production-readiness criteria](#17-roadmap-and-production-readiness-criteria)
- [18. Upstream standards and further reading](#18-upstream-standards-and-further-reading)

## 1. Motivation and problem statement

Personal AI assistants increasingly help people research products, find services, compare options and prepare multi-step tasks. A consumer goal often crosses multiple applications and vendors. Each vendor can have its own consent requirements, capability descriptions, transaction constraints, account state and recovery mechanisms.

Consider a user who asks a personal agent to organize a family holiday:

- Research transport and accommodation options.
- Compare prices in the user's currency and remain within a ceiling.
- Understand the restrictions and cancellation policies of each option.
- Ask for the user's approval before committing to a reservation.
- Track confirmations and preserve a consistent view of the overall itinerary.
- Handle an unavailable option, expired approval or cancelled reservation.
- Present the final outcome and any follow-up items to the user.

Connecting to a service is only one part of the problem. The assistant must also coordinate **the entire journey**, respecting permissions and constraints throughout. UPAPS explores a standardized model for this coordination.

### 1.1 Problems addressed by the suite

| Problem | Reference response | Benefit |
|---|---|---|
| Fragmented journeys | A journey record containing goal, ordered steps and budget | One explicit view of the user's objective |
| Unclear authority | Separate agent and human roles; scoped, expiring consent | An agent cannot approve its own simulated transaction |
| Repeated requests after timeout | Atomic mutation receipt keyed by owner, role and request ID | Duplicate local mutations are avoided |
| Currency and spend ambiguity | Integer minor-unit values and a journey currency label | Deterministic local reservation arithmetic |
| Unverified completion | Distinguish proposal, approval and simulated receipt | Do not treat planning as completion |
| Disconnected service capabilities | Restricted metadata adapters | Read descriptive capabilities without accepting implicit authority |
| Weak operational visibility | Typed event queue, aggregated measures and dashboard | Surface failure, rejection and processing backlog |
| Uncontrolled learning | Candidate improvement record and explicit human review | Learning proposals cannot change runtime behavior by themselves |
| Recovery complexity | Local state and descriptive recovery recommendations | Review unresolved outcomes before taking further action |

### 1.2 Relationship to existing standards

UPAPS is proposed as a complementary journey and state-management layer, not a competing implementation of these existing standards.

| Standard / system | Primary role in the wider ecosystem | UPAPS relationship |
|---|---|---|
| Poppy (Personal Agent Protocol) | Discover services and establish authorized interactions with participating businesses | Read a specifically configured Poppy 1.0 manifest; future business interaction depends on its official authorization rules |
| MCP | Publish and access model-facing tools and resources | Read a page of tool capability names using the official Python SDK; no tool execution |
| A2A | Describe agents and communicate task state across agent systems | Read a configured Agent Card and skill IDs; no task delegation over the network |
| AP2 | Authorize payments through verifiable mandates and trusted surfaces | Offline consistency review of synthetic decoded claims; no signature verification or payment initiation |
| Meta Muse Model API | Generative model inference | Produce a draft-only checklist; no tool loop or native consumer product integration |
| UPAPS (proposed) | Journey state, local authorization, simulated lifecycle, observability and controlled learning | Reference state transitions, schema, fixtures and tests |

## 2. Core design principles

1. **Human authority is independent of the model.** The host application establishes the operator or agent principal. An envelope cannot claim its own role or grant itself permission.
2. **Default denial.** Unknown operations, incorrect roles, missing consent, untrusted fixtures and invalid state transitions are rejected.
3. **Consent is scoped and time-bounded.** The local decision involves a specific service and action, with explicit expiry and revocation.
4. **Plan before committing.** Generated content is a suggestion. Deterministic checks and an independent operator decision govern the simulated transaction lifecycle.
5. **Avoid duplicate effects.** Local mutation receipts tie requests to their owner, role, ID and fingerprint inside the same database transaction.
6. **Separate action from evidence.** A proposed action is not an approval; an approval is not a completed action; a synthetic receipt is not externally verified evidence.
7. **Minimize telemetry.** Aggregate operational information is kept apart from user content, credentials, prompts and sensitive context.
8. **Never infer external authority from metadata.** A manifest, tool catalogue or Agent Card describes capabilities; it does not establish authentication or consent.
9. **Govern improvement.** Candidate feedback and improvement data can be reviewed by humans, but do not deploy changes or modify code automatically.
10. **Complement official standards.** External compatibility is demonstrated against official versioned interfaces and requires separate integration testing.

## 3. End-to-end architecture

### 3.1 Conceptual ecosystem

The following diagram distinguishes the local reference runtime from separately invoked provider interfaces and telemetry. There is no autonomous bridge from a model output to an external service operation.

```mermaid
flowchart TB
    H["Human operator / host application"]
    M["Agent-generated draft or synthetic plan"]
    H --> C["Trusted local client"]
    M --> C
    C --> E["UPAPS envelope & role validation"]
    E --> J["Journey protocol engine"]
    J --> S[("SQLite journey records")]
    J --> Q[("Local mutation receipts")]
    J --> O[("Local event counters")]
    H --> I["Explicitly invoked interoperability profiles"]
    I --> MU["Muse Model API draft"]
    I --> PO["Poppy manifest"]
    I --> MC["MCP catalogue"]
    I --> AA["A2A Agent Card"]
    I --> AP["AP2 offline claim review"]
    O --> T["Synthetic / operator-test telemetry producer"]
    T --> D[("Durable telemetry queue")]
    W["Aggregation workers"] --> D
    D --> G[("Aggregate metric rows")]
    G --> API["Authenticated metrics API"]
    API --> DASH["Journey intelligence dashboard"]
```

### 3.2 Component responsibilities

| Component | Source | Responsibilities |
|---|---|---|
| Envelope and principal | [upaps/engine.py](upaps/engine.py) | Validate operation and payload field set, role and request fingerprint |
| Local journey and transaction runtime | [upaps/engine.py](upaps/engine.py) | Store records, reserve budget, transition state and record local acknowledgements |
| In-process client and fixtures | [upaps/demo.py](upaps/demo.py) | Sample request construction and synthetic industry journeys |
| Protocol request schema | [specifications/request.schema.json](specifications/request.schema.json) | Machine-readable 0.1 request shapes |
| Schema generator | [specifications/generate.py](specifications/generate.py) | Generate schema from the reference operation registry |
| Provider interfaces | [upaps/adapters.py](upaps/adapters.py) | Operator-driven draft generation, metadata discovery and offline claim review |
| Observation wrapper | [upaps/instrumentation.py](upaps/instrumentation.py) | Collect bounded aggregate attempt metrics without exporting request content |
| Telemetry store and worker | [upaps/telemetry.py](upaps/telemetry.py) | Idempotent ingestion, queue claiming, aggregation and acknowledgement |
| Dashboard server | [upaps/dashboard.py](upaps/dashboard.py) | Authenticated ingestion and metrics endpoints, static dashboard delivery |
| Web interface | [upaps/web/](upaps/web/) | Mode filter, processing counters, operation bars and outcome table |
| Deployment | [deployment/](deployment/) | Docker Compose and Kubernetes topology templates |
| Conformance and integration tests | [tests/](tests/) | Local state invariants, role checks, fixture and SDK contracts, worker and HTTP behavior |

### 3.3 Trust and data boundaries

The host application, not the model, is responsible for constructing the principal from independently established identity. The engine is an in-process library and does not implement OAuth or authentication itself. Anyone who has arbitrary code access to the embedding process can construct a principal; this is why the reference must not be exposed as a production service.

The local journey core never makes network calls. The external adapters are separately invoked by an operator, accept only bounded inputs and return draft text or limited descriptive metadata. For network-connected operation, the deployment operator must independently authorize and control the destination; service-supplied or model-generated links must not turn into network authority.

The telemetry pipeline receives only typed event metadata. Raw goal text, agent prompts, user identities, payment information, receipts and credentials are not telemetry inputs. The aggregate API uses separate read and ingest authorization tokens.

For further system boundaries and deployment evolution, see [architecture/README.md](architecture/README.md).

## 4. Protocol catalogue and detailed semantics

The identifiers below belong to this project's proposed draft. They do not imply upstream registration, acceptance or standardization.

### Protocol summary

| ID | Protocol | Reference operations | Core invariant |
|---|---|---|---|
| UPAPS-01 | Personal Agent Journey Protocol | journey.plan | A journey has an owner, goal, ordered steps and budget |
| UPAPS-02 | Personal Agent Trust Protocol | trust.register, trust.check | Only the operator registers local trust fixtures |
| UPAPS-03 | Personal Agent Consent Protocol | consent.grant, consent.revoke | Only the operator controls scoped consent |
| UPAPS-04 | Personal Agent Transaction Lifecycle Protocol | transaction.propose, transaction.approve, transaction.complete, transaction.cancel | Budget and approval constraints are checked before simulated progression |
| UPAPS-05 | Personal Agent Negotiation Protocol | negotiation.compare | Offers are compared using matching currency and budget |
| UPAPS-06 | Personal Agent Preference Portability Protocol | preference.set, preference.get | Preferences are scoped to the owner |
| UPAPS-07 | Personal Agent Outcome Verification Protocol | outcome.verify | Verify local receipt-backed simulation state only |
| UPAPS-08 | Personal Agent Subscription Protocol | subscription.track, subscription.cancel | Local renewal tracking must not imply cancellation with a real vendor |
| UPAPS-09 | Personal Agent Collaboration Protocol | collaboration.assign, collaboration.finish | Record local tasks without outbound delegation |
| UPAPS-10 | Personal Agent Feedback Protocol | feedback.record | User review data is explicitly supplied |
| UPAPS-11 | Personal Agent Safety Protocol | safety.check | Local checks deny actions lacking trust or current consent |
| UPAPS-12 | Personal Agent Observability Protocol | observability.summary | Report owner-local operation counts |
| UPAPS-13 | Personal Agent Memory Protocol | memory.put, memory.get, memory.delete | Owner-scoped expiring records with explicit write/delete |
| UPAPS-14 | Personal Agent Recovery Protocol | recovery.review | Return guidance; never blindly retry an action |
| UPAPS-15 | Personal Agent Self-Improvement Protocol | improvement.propose, improvement.review | Review proposals without altering executable behavior |

### UPAPS-01 — Personal Agent Journey Protocol

**Problem:** The user's goal is often larger than any individual service interaction.

**Application:** Travel planning, educational enrollment preparation, shopping comparison, event organization and administrative support.

**Operation:** journey.plan accepts goal, budget_minor, currency and steps. The result contains a generated journey ID, a copy of the requested goal and plan, and reserved_minor initially equal to zero.

**Reference behavior:** Validate a non-empty ordered list of up to 50 steps and bounded integer budget; persist the journey within the owner's record namespace. Future proposals reference this journey ID.

**Example:** A user plans a trip with transport and accommodation review steps and a maximum budget in INR. The journey captures the constraints before any local proposals are made.

**Limitation:** Ordered descriptions do not yet establish a durable distributed dependency graph, provider binding, calendar orchestration or real reservations.

### UPAPS-02 — Personal Agent Trust Protocol

**Problem:** Service descriptions alone do not establish reliability or identity.

**Operations:** trust.register accepts service and verified; trust.check accepts service and returns the local registration state.

**Authorization:** Registration is operator-only. A model cannot change the status simply by producing an assertion.

**Applications:** Maintain test service registrations in a simulated shopping, scheduling or support journey. Other protocol domains can refer to the same local service identifier.

**Limitation:** The verified field is an operator-supplied fixture; it is not a signature check, certificate validation, provider accreditation, merchant identity proof or fraud assessment.

### UPAPS-03 — Personal Agent Consent Protocol

**Problem:** User permission may be restricted to one action, service, purpose or period, and may be withdrawn.

**Operations:** consent.grant accepts service, action and expires_at; consent.revoke accepts service and action.

**Reference behavior:** Grant or revoke an owner-local service/action consent record. The service must be locally trusted before granting consent; the bounded expiry is a Unix timestamp. Recognized actions are purchase, read, book and cancel.

**Application:** Permit a synthetic hotel proposal for a limited period, then revoke the permission if the user changes their mind.

**Invariant:** A subsequent safety decision or transaction progression checks current consent, not a previous model response.

**Limitation:** Local consent does not grant actual OAuth scopes or create third-party authorization. Real integrations require the service's supported authorization and revocation flow.

### UPAPS-04 — Personal Agent Transaction Lifecycle Protocol

**Problem:** Multi-step task state should survive retries and avoid counting or approving the same local action twice.

**Reference state transitions:**

| Operation | Required payload | Meaning |
|---|---|---|
| transaction.propose | journey, service, amount_minor | Create simulated proposal and reserve budget after local consent check |
| transaction.approve | transaction | Operator accepts an existing proposal; consent rechecked |
| transaction.complete | transaction, receipt | Operator records a synthetic receipt after approval and current consent |
| transaction.cancel | transaction | Operator cancels proposed/approved local record and releases reservation |

**Applications:** Model reservations, sample order progression and budget tracking.

**Invariant:** Proposal amounts cannot exceed the remaining journey budget. No completed/cancelled state can advance through approval again. A completed record's reservation represents simulated spend, not an external charge.

**Limitation:** No real order placement, payment, refund, refund reconciliation, delivery confirmation or external Saga execution is included. Cancellation is local state only.

### UPAPS-05 — Personal Agent Negotiation Protocol

**Problem:** Users should be able to compare alternatives within their constraints before authorizing a decision.

**Operation:** negotiation.compare accepts offers, budget_minor and currency. Each offer includes service, amount_minor and currency.

**Reference behavior:** Filter to matching currency and amounts within budget; sort results by amount, then service. Cross-currency offers are excluded rather than converted with an unverified exchange rate.

**Applications:** Compare hotel quotes, service estimates and subscription offers supplied by the user or a controlled fixture.

**Limitation:** No automatic negotiation with merchants, purchasing, dynamic price manipulation or live retrieval of offers. Comparison results are suggestions, not recommendations about investment products.

### UPAPS-06 — Personal Agent Preference Portability Protocol

**Problem:** Users want agents to remember relevant preferences without repeatedly exposing their private context.

**Operations:** preference.set accepts key and value, and preference.get accepts key.

**Authorization:** Only the operator sets a preference. A read returns the owner-local value or a missing record. The acknowledgement of a write does not echo the private value.

**Applications:** Aisle-seat preference, preferred display language or contact hours in synthetic journeys.

**Limitation:** The current implementation stores local preferences; it does not implement consented cross-provider export/import, fine-grained sharing or encryption at rest. Use synthetic values only.

### UPAPS-07 — Personal Agent Outcome Verification Protocol

**Problem:** An agent's assertion that a task succeeded may be inaccurate unless evidence and state agree.

**Operation:** outcome.verify accepts a transaction ID and reports whether its local simulated state is completed and contains a receipt.

**Applications:** Distinguish a proposed itinerary component from a completed simulated component; identify which local steps still need review.

**Limitation:** A synthetic receipt is not proof that an external payment or reservation occurred. Independent provider proof, signature verification and dispute handling require future integrations.

### UPAPS-08 — Personal Agent Subscription Protocol

**Problem:** Recurring obligations can be difficult to monitor across services.

**Operations:** subscription.track accepts subscription, renewal_at, amount_minor and currency. subscription.cancel accepts subscription.

**Reference behavior:** Record a future renewal and local tracked state, with an operator-only transition to CANCELLED_LOCAL.

**Applications:** Prepare a list of fictional software subscriptions or membership renewals for review.

**Limitation:** No automatic recurring payments, provider cancellation requests, price change subscriptions or account mutations. A local cancellation marker is not confirmation from a provider.

### UPAPS-09 — Personal Agent Collaboration Protocol

**Problem:** A complex goal may require dividing work into well-defined tasks with clear ownership and completion markers.

**Operations:** collaboration.assign accepts journey, task and participant; collaboration.finish accepts task ID.

**Reference behavior:** Create an owner-local ASSIGNED_LOCAL task record and let the operator mark it FINISHED.

**Applications:** Divide a sample family trip into itinerary review and calendar preparation, or divide a research goal into several file-review tasks.

**Limitation:** This protocol models local assignment and status only. It does not send network messages, create agents, acquire additional permissions or execute arbitrary code.

### UPAPS-10 — Personal Agent Feedback Protocol

**Problem:** User satisfaction and reported friction are valuable signals for evaluating agent journeys.

**Operation:** feedback.record accepts journey, rating and comment. The rating is an integer from 1 through 5.

**Authorization:** The operator records feedback. This is explicit data about the journey rather than automatically inferred sentiment.

**Applications:** Rate the usefulness of a synthetic product comparison or report that an itinerary omitted a preference.

**Limitation:** Feedback is stored locally. No automatic fine-tuning, user profiling, causal inference or model deployment occurs.

### UPAPS-11 — Personal Agent Safety Protocol

**Problem:** Model-generated requests must not be treated as having permission to execute.

**Operation:** safety.check accepts service and action.

**Reference behavior:** Verify whether the owner has a locally trusted fixture and currently valid consent for that action.

**Applications:** Display whether a sample service action may be considered for review.

**Limitation:** This is a deterministic local policy check, not an intrusion detection system, identity provider, external service authorization or comprehensive policy engine. A true result cannot substitute for independent approval and provider authorization.

### UPAPS-12 — Personal Agent Observability Protocol

**Problem:** Operators need to understand agent workflow volume and failure without exposing user content.

**Operation:** observability.summary takes an empty payload and reports owner-local successful operation counts.

**0.2 extension:** A separate typed telemetry queue and worker aggregate fixture and operator-test event counts, outcomes and elapsed times. The dashboard presents processed totals, pending queue depth and operation breakdowns.

**Applications:** Monitor rejection rates, processing lag and distribution of protocol activity, using aggregate data rather than personal context.

**Limitation:** The local engine's summary counts accepted operations. The separate observed attempt pipeline also counts failed and rejected attempts; neither is an external transaction or conversion metric.

### UPAPS-13 — Personal Agent Memory Protocol

**Problem:** Agent continuity requires useful context while respecting privacy, scope and deletion.

**Operations:** memory.put accepts key, value and expires_at; memory.get and memory.delete accept key.

**Authorization:** Put and delete are operator-only. Reads are scoped to the current owner and return no value for an expired entry. An expired record is removed on read.

**Application:** Remember a synthetic travel constraint until a specified expiry; let the operator explicitly remove it.

**Limitation:** No vector retrieval, cross-device memory sync, GraphRAG, automatic purging of backups or encryption at rest is implemented. Do not use sensitive or regulated data in the current store.

### UPAPS-14 — Personal Agent Recovery Protocol

**Problem:** A timeout or interruption can leave uncertainty about whether an intended operation completed.

**Operation:** recovery.review accepts transaction ID.

**Reference behavior:** Return a review recommendation based on the stored state:

| State | Recommendation |
|---|---|
| PROPOSED | review_or_cancel |
| APPROVED | reconcile_receipt_or_cancel |
| COMPLETED | review_receipt |
| CANCELLED | no_action |

**Application:** After an interrupted simulated itinerary, inspect unresolved proposals before attempting further work.

**Limitation:** Recovery guidance does not execute retries, compensation, external refund requests or account mutations. Any real recovery strategy must reconcile independently authenticated provider evidence.

### UPAPS-15 — Personal Agent Self-Improvement Protocol

**Problem:** Improvements to agent behavior should be measurable and reviewable instead of silently altering runtime policy.

**Operations:** improvement.propose accepts description, baseline and candidate; improvement.review accepts proposal and accept.

**Reference behavior:** Store proposed baseline and candidate scores (0–100) and a PENDING_REVIEW state. Only an operator can review the record. Acceptance requires candidate score to exceed baseline and produces APPROVED_FOR_MANUAL_REVIEW; otherwise rejection is available.

**Applications:** Propose a revised itinerary presentation, a clearer clarification prompt or a new evaluation rule; review evidence manually before implementing changes.

**Limitation:** Scores are supplied input values, not independently computed model evaluation results. Approval records are not automatic code changes, rollout authorization or model fine-tuning. A production evaluation system would need controlled datasets, independent measurement, reproducibility, review and rollback.

## 5. Request and response specification

### 5.1 Envelope

A draft 0.1 request contains exactly four fields.

```json
{
  "version": "0.1",
  "id": "journey-example-001",
  "operation": "journey.plan",
  "payload": {
    "goal": "Synthetic family trip",
    "budget_minor": 10000,
    "currency": "INR",
    "steps": ["review transport", "review accommodation"]
  }
}
```

| Field | Meaning |
|---|---|
| version | Draft wire version. Unknown versions are rejected. |
| id | Required bounded request identifier, unique within the relevant local command scope. |
| operation | A registered operation string. Unknown operations are rejected. |
| payload | Exact operation-specific fields; unknown/missing fields are rejected. |

The trusted principal is supplied separately by the embedding program. It is deliberately **not** embedded in the message. A client cannot elevate a request by inserting a role field.

A successful response has version, id and result. IDs generated by the engine differ across executions. Illustrative result:

```json
{
  "version": "0.1",
  "id": "journey-example-001",
  "result": {
    "id": "generated-journey-id",
    "goal": "Synthetic family trip",
    "budget_minor": 10000,
    "currency": "INR",
    "steps": ["review transport", "review accommodation"],
    "reserved_minor": 0
  }
}
```

### 5.2 Serialization and validation

- All request objects have strict field sets; payload types and contextual constraints are verified by the runtime.
- Financial-style amounts are integer minor-unit values. For a two-decimal currency, 10,000 minor units represent 100 major units; this is illustrative budget arithmetic, not a payment.
- Time values are Unix seconds. Consent and memory expiry are evaluated against the configured clock.
- The schema specifies the request shape; the engine independently verifies state, roles, expiry, budgets, owner-local records and contextual constraints.
- The reference uses SHA-256 fingerprints of canonical request JSON to match mutated requests to stored local acknowledgements.
- Application errors are raised as local ProtocolError exceptions; a standardized network error envelope is future work.

See [specifications/README.md](specifications/README.md) and [request.schema.json](specifications/request.schema.json) for the full draft, and regenerate the schema when the operation registry changes:

```sh
PYTHONPATH=. python specifications/generate.py
```

### 5.3 Principal and role model

| Role | Scope |
|---|---|
| agent | May plan, compare, propose initially valid local transactions, query local state and record certain non-authorizing proposals |
| human | May execute the same operations and also establish local trust, grant/revoke consent, approve/complete/cancel simulated transactions, set preferences, finish tasks, record feedback, alter memory and review improvement proposals |

The exact operator-only set is defined in the engine. A host must authenticate the operator independently. The reference does not supply an identity provider, browser login or trusted approval UI for real transactions.

## 6. Journey lifecycle and transaction consistency

### 6.1 Synthetic step workflow

```mermaid
sequenceDiagram
    participant H as Human fixture
    participant A as Local agent
    participant E as UPAPS engine
    participant DB as SQLite
    A->>E: journey.plan
    E->>DB: persist goal and budget
    H->>E: trust.register and consent.grant
    A->>E: transaction.propose
    E->>DB: reserve budget and store PROPOSED
    H->>E: transaction.approve
    E->>DB: check consent and record APPROVED
    H->>E: transaction.complete with fixture receipt
    E->>DB: check consent and record COMPLETED
    A->>E: outcome.verify
    E-->>A: local simulation result
```

This is a demonstration sequence only. A real customer-facing flow would require authenticated human approval, supported merchant interfaces, provider evidence and consent reconciliation. The existing demo deliberately generates both principals as synthetic fixtures.

### 6.2 State machine

```mermaid
stateDiagram-v2
    [*] --> PROPOSED
    PROPOSED --> APPROVED: Human review + current consent
    PROPOSED --> CANCELLED: Human cancels
    APPROVED --> COMPLETED: Human records simulated receipt
    APPROVED --> CANCELLED: Human cancels
    COMPLETED --> [*]
    CANCELLED --> [*]
```

### 6.3 Budget invariant

For each local journey:

- Available budget = budget_minor minus reserved_minor.
- A new proposal must fit within available budget.
- A proposal increases the reserved amount.
- Cancellation of a proposed or approved record decreases it.
- Completion preserves the amount as simulated spent budget.

The engine prevents negative amounts and proposals exceeding the remaining budget within the same transactional store. It does not implement exchange-rate conversion, split settlement, refund processing, merchant holds or distributed money movement.

### 6.4 Atomic local write and replay

Mutations run inside a SQLite transaction. The record change, operation counter and command acknowledgement are committed together, or rolled back together. Replaying an identical mutation ID in the same owner and role returns the previous acknowledgement. Reusing that ID for a different fingerprint raises a conflict.

Read operations are evaluated fresh, including expiry and revocation decisions. An old acknowledgement describes what happened earlier and is not proof that a permission is still current.

This local guarantee is intentionally narrower than distributed exactly-once delivery. External systems have separate failure modes and must support independently verified retry and reconciliation contracts.

## 7. Interoperability with Muse, Poppy, MCP, A2A and AP2

### 7.1 Meta Muse draft planning

The adapter uses the Meta Model API Responses surface to request a short draft checklist from an operator-supplied non-sensitive goal. It extracts final output text and does not configure tool calls or interpret generated instructions as executable actions.

**Useful application:** Produce an initial holiday planning outline that a host could review before forming a valid journey.plan request.

**Important distinction:** This is a Model API interface, not native access to the consumer-facing Muse product. A live request requires the operator's authorized Model API credentials. This repository does not provide those credentials.

### 7.2 Poppy discovery

The Poppy profile loads one explicitly configured canonical well-known 1.0 manifest. It projects organization and scope names as descriptive information. It neither follows manifest-advertised action endpoints nor establishes identity, OAuth sessions, consent or transactions.

**Useful application:** Preview a participating service's published capabilities to inform a user-approved integration design. Redirects are intentionally refused by the reference profile; the canonical endpoint must be explicitly configured. Thus the profile implements a bounded discovery subset, not full Poppy interoperability.

### 7.3 MCP capability catalogue

The MCP adapter uses the pinned official Python SDK to initialize an authorized Streamable HTTP server and list a single page of tool names. The capability catalogue is descriptive only; tools are never invoked. The local test uses a real in-memory MCP SDK server/client session.

**Useful application:** Display the available capabilities of a test integration before determining what a user may authorize and what the downstream service supports.

**Limitation:** Remote transport and provider-specific authentication are not verified here. The result is not a grant of authority.

### 7.4 A2A Agent Card discovery

The A2A profile loads a configured canonical Agent Card and projects the agent name and skill IDs. Card-declared endpoints are not contacted.

**Useful application:** Prepare a catalogue of approved service agents for a future agent collaboration layer.

**Limitation:** No live task submission, task streaming, card trust verification or cross-agent delegation is included.

### 7.5 AP2 checkout-claim review

The AP2 profile accepts synthetic decoded closed checkout and payment claims and checks expiry, expected currency/amount and checkout binding consistency. Its result always explicitly distinguishes consistency from signature verification or payment authorization.

**Useful application:** Demonstrate how a local journey's anticipated budget could be checked against synthetic checkout evidence before an independently authorized review.

**Limitation:** This is not an AP2 verifier or payment adapter. Real checkout or payment requires a participating provider sandbox, trusted user interface, standards-compliant cryptographic and credential verification, independently established approval and official service integration. No raw payment credentials are required or submitted by the reference.

### 7.6 Integration contract matrix

| Profile | Request capability | Returned data | Verification performed here |
|---|---|---|---|
| Muse | One operator-initiated text draft | Draft text | Transport fixture |
| Poppy | One configured manifest read | Organization, domain and scope names | Transport fixture |
| MCP | SDK initialize, one catalogue page | Tool names and truncation indicator | Real in-memory SDK contract |
| A2A | One configured Agent Card read | Agent name and skill IDs | Transport fixture |
| AP2 | Offline consistency review | Explicit non-authorizing review status | Synthetic decoded-claim tests |

For official references, configuration details and restricted behavior see [integrations/README.md](integrations/README.md).

## 8. Twenty reference applications and business use cases

Every application below is a **synthetic scenario of the same reference engine**, not an individually integrated provider application. Each contains two fixture steps and uses the local journey, consent, simulated transaction, outcome and feedback mechanisms.

| Scenario | Example fixture steps | Potential future application of the protocol suite |
|---|---|---|
| shopping | catalog, delivery | Compare products, plan a purchase and later review delivery or return status |
| travel | flight, hotel | Maintain itinerary constraints across transport and accommodation |
| healthcare | appointment, reminder | Coordinate administrative appointment scheduling and reminders with patient permission |
| insurance | claim-document-review, status | Prepare administrative claim document checklists and status review |
| banking | document-checklist, support | Coordinate account-service questions and document readiness, not transactions |
| recruitment | role-review, interview | Track user-selected roles and interview preparation |
| education | course, enrollment | Compare courses and prepare enrollment steps |
| real-estate | listing, visit | Organize property research and viewing preparation |
| restaurant | menu, reservation | Review menus, preferences and reservation options |
| entertainment | event, tickets | Coordinate event research and ticket review |
| subscription | renewal-review, support | Monitor upcoming renewals and prepare cancellation/support requests |
| government | application-checklist, appointment | Prepare public-service document checklists and appointment plans |
| home-maintenance | assessment, service | Coordinate service estimates and scheduling preparation |
| vehicle | inspection, service | Track inspection and service requirements |
| events | venue, catering | Compare venues, catering constraints and milestones |
| logistics | pickup, tracking | Model pickup and shipment tracking state |
| telecommunications | plan, support | Compare plans and prepare support interactions |
| productivity | calendar, reminder | Organize an agenda and reminder plan |
| customer-support | case, resolution | Track local support case progression |
| family | activity, transport | Plan group activities and transport under shared constraints |

The healthcare, finance, insurance and government examples are administrative simulations only. They do not handle real credentials, make professional decisions or execute real transactions.

## 9. Executable reference example

### 9.1 Run the built-in travel demonstration

```sh
python -m upaps.demo travel
```

The demonstration creates a synthetic travel goal and fixture services. It creates local proposals, records synthetic human decisions, checks simulated receipts and returns aggregate operation metrics. No business is contacted and no money moves.

Run all 20 industry fixtures:

```sh
python -m upaps.demo all
```

### 9.2 Use the in-process Python client

The following example constructs a valid synthetic plan and compares local fixture offers. It does not contact providers.

```python
from upaps import Engine, Principal
from upaps.demo import LocalClient

engine = Engine()
agent = LocalClient(engine, Principal("synthetic-user"))

try:
    journey = agent.call("journey.plan", {
        "goal": "Synthetic trip planning",
        "budget_minor": 10000,
        "currency": "INR",
        "steps": ["review transport", "review accommodation"]
    })

    comparison = agent.call("negotiation.compare", {
        "budget_minor": 10000,
        "currency": "INR",
        "offers": [
            {"service": "fixture-a", "amount_minor": 6000, "currency": "INR"},
            {"service": "fixture-b", "amount_minor": 4000, "currency": "INR"}
        ]
    })
    print(journey["id"])
    print(comparison["offers"])
finally:
    engine.close()
```

For a new reference application, add a non-sensitive synthetic scenario to the fixture catalogue, define explicit goals and constraints, and add tests for desired failure and success states. Do not claim real service support until an independently authorized provider integration has passed its contract tests.

## 10. Analytics and distributed telemetry

The telemetry layer is separate from journey state. It is designed to explore a scalable operational analytics pattern without exporting user goals or transaction details.

### 10.1 Data flow

```mermaid
flowchart LR
    E["Synthetic fixture / operator-test attempt"]
    E --> ING["Validated ingestion"]
    ING --> Q[("Durable event queue")]
    W1["Worker A"] --> Q
    W2["Worker B"] --> Q
    Q --> MET[("Aggregate metrics")]
    MET --> API["Read API"]
    API --> D["Dashboard"]
```

### 10.2 Event envelope

The aggregate pipeline accepts exactly five metadata fields:

| Field | Meaning |
|---|---|
| id | Unique event retry identifier |
| operation | Allowlisted reference operation or provider-report operation |
| outcome | success, rejected or failed |
| mode | fixture or operator-test |
| duration_ms | Bounded integer elapsed time in milliseconds |

No user identity, prompt, sensitive payload, receipt, account or payment information is part of this event model. A duration of zero for seeded fixtures is a placeholder and should not be interpreted as a real latency measurement.

### 10.3 Database and worker model

The implementation supports:

- SQLite for local execution and tests. Workers claim updates under a local transaction.
- An optional PostgreSQL backend designed for concurrent workers. Workers claim pending rows transactionally using row locking and skip locked rows. The database stores unique event IDs and grouped metrics.
- Shared transaction boundaries for aggregate increments and marking events processed. A rolled-back batch leaves pending events available for later review/processing.
- Idempotent event ingestion: retries with identical event data are recognized; conflicting data under the same event ID is rejected.
- A deterministic fixture seed: repeating the seed does not count the same synthetic events twice.

PostgreSQL deployment has not been validated in the local environment; the dedicated database contract test and CI job require their own successful run.

### 10.4 Dashboard experience

Open the local dashboard after configuring separate read and ingest tokens. It displays:

- Total processed aggregate events.
- Pending queue depth.
- Successful outcome percentage for the selected mode.
- Operation distribution with horizontal bars.
- A tabular breakdown by operation, mode, outcome, count and average duration.
- A filter for all events, fixture events and operator-test events.

The UI is a responsive HTML/CSS/JavaScript interface served by the reference server. It uses plain text rendering for returned metadata and does not retain the read token in browser storage. It is not a deployed commercial analytics product, an identity service, or a public multi-tenant dashboard.

### 10.5 Metrics meaning and limitations

An operation event is not a unique consumer journey, payment, revenue figure, conversion, session or user. The explicit observation wrapper measures local attempts; a retry can be a new attempt even when the engine correctly returns a prior mutation receipt. Fixture and operator-test metrics must remain separate from a real product's user analytics.

The 0.2 fixture seed processed 280 operation events from the 20 synthetic journeys, with zero pending after a complete local drain. The local test exercised four concurrent workers processing 250 events without double counting. These are functional tests, not a distributed load or latency benchmark.

## 11. Technology stack and repository layout

### 11.1 Implemented stack

| Layer | Technology |
|---|---|
| Domain and protocol reference | Python 3.11+ |
| Request contract | JSON Schema draft 2020-12 |
| Journey state and receipts | SQLite |
| Optional telemetry persistence | PostgreSQL (psycopg), SQLite |
| Provider HTTP profiles | Python standard library, optional MCP 1.29.0 SDK and httpx 0.28.1 |
| Dashboard API | Python standard-library HTTP server |
| Dashboard | HTML, CSS, JavaScript |
| Cross-language examples | TypeScript and Go envelope helpers |
| Container configuration | Dockerfile, Docker Compose |
| Cluster configuration | Kubernetes Deployment and private ClusterIP Service templates |
| Automated verification | Python unittest, GitHub Actions, JavaScript syntax check |

### 11.2 Directory structure

```text
.
├── README.md                         # Main project design and guide
├── pyproject.toml                    # Package, extras and commands
├── Dockerfile                        # Container build definition
├── .github/workflows/ci.yml           # Conformance and PostgreSQL contract jobs
├── architecture/
│   └── README.md                     # System design and roadmap
├── specifications/
│   ├── README.md                     # Draft wire semantics and protocol catalogue
│   ├── request.schema.json            # Machine-readable request schema
│   └── generate.py                   # Registry-to-schema generation
├── upaps/
│   ├── engine.py                     # Fifteen-domain deterministic engine
│   ├── demo.py                       # Local client and 20 synthetic scenarios
│   ├── adapters.py                   # Bounded provider interfaces
│   ├── instrumentation.py           # Aggregate-only attempt observation
│   ├── telemetry.py                 # Typed queue and aggregation worker
│   ├── dashboard.py                 # HTTP API and dashboard service
│   └── web/                         # HTML/CSS/JS analytics dashboard
├── integrations/README.md             # Provider profile limitations and setup
├── examples/README.md                 # Scenario catalogue
├── sdk/
│   ├── go/                          # Go request/response envelope example
│   └── typescript/                  # TypeScript envelope example
├── deployment/
│   ├── README.md                    # Deployment and operations guidance
│   ├── compose.yaml                 # PostgreSQL + worker + dashboard template
│   └── kubernetes.yaml              # Private service and replica templates
└── tests/
    ├── test_engine.py               # Reference engine and invariant tests
    ├── test_adapters.py             # Provider fixture and MCP SDK tests
    └── test_telemetry.py            # Queue, authorization and HTTP tests
```

The Go and TypeScript sources illustrate envelope construction; they are not full authenticated network SDKs. The Python local client is the primary working reference interface.

## 12. Getting started and deployment

### 12.1 Quickstart

Use Python 3.11 or later. Clone the repository and run the synthetic examples without optional runtime packages:

```sh
git clone https://github.com/suhasagg/Universal-Personal-Agent-Protocol-Suite-UPAPS-.git
cd Universal-Personal-Agent-Protocol-Suite-UPAPS-
python -m unittest discover -s tests -v
python -m upaps.demo travel
python -m upaps.demo all
```

Install optional dependencies for the interoperability and PostgreSQL profiles only when needed:

```sh
python -m pip install '.[interop,postgres]'
```

The package exposes upaps-demo, upaps-adapter, upaps-telemetry and upaps-dashboard console commands.

### 12.2 Local telemetry demonstration

```sh
python -m upaps.telemetry seed
python -m upaps.telemetry drain
```

The seed uses synthetic events and is repeatable. The default database is a local telemetry.db file excluded from version control. To continuously process a local queue, run the worker command:

```sh
python -m upaps.telemetry worker
```

To view the dashboard, configure distinct randomly generated read and ingest tokens in the local environment (each at least 24 characters). See the [deployment guide](deployment/README.md) for the environment variable names and local authorization requirements. Then run:

```sh
python -m upaps.dashboard
```

The server listens on loopback by default. Open http://127.0.0.1:8080 and provide the read token. Do not commit secrets, expose the development instance publicly or reuse model/API credentials as dashboard tokens.

### 12.3 Docker Compose design

The Compose definition contains three service roles:

1. PostgreSQL 16 as durable aggregate telemetry storage.
2. The dashboard/API process, whose host port is bound to loopback.
3. A separate telemetry aggregation worker.

Use operator-managed credentials and a compatible private database DSN, and read [deployment/README.md](deployment/README.md) before starting the services. The templates do not contain real service credentials.

### 12.4 Kubernetes design

The sample manifests define two dashboard replicas, a private ClusterIP Service, and two worker replicas using an independently managed PostgreSQL instance. The container runs as a non-root user with a read-only root filesystem and reduced privileges. Deployment requires an independently provisioned secret containing the database DSN and separate dashboard read/ingest tokens, an approved container image, and an authorized environment.

No public ingress or externally reachable payment service is supplied. The provided templates are configuration artifacts, not evidence that a cluster was deployed or that production readiness checks passed.

### 12.5 Deployment choices

| Environment | Intended use | Verification state |
|---|---|---|
| Local Python + SQLite | Education, development, synthetic demos | Locally tested |
| Optional MCP SDK | Provider profile contract development | Real in-memory SDK contract tested |
| PostgreSQL | Durable aggregation using multiple workers | Backend implemented; database verification pending |
| Compose | Isolated developer integration topology | YAML parsed; runtime not exercised |
| Kubernetes | Private-cluster deployment design | YAML parsed; cluster not deployed |
| Live provider services | Authorized interoperability tests | Requires independent provider configuration, credentials and contract verification |

## 13. Security, privacy and governance

### 13.1 Security requirements and reference behavior

| Concern | Implemented reference control | Additional production requirement |
|---|---|---|
| Role escalation | Host-supplied principal and operator-only operations | Independently authenticated identities and authorization middleware |
| Scope and expiry | Local trust/consent checks and revocation | Provider-supported access scopes and revocation contracts |
| Invalid commands | Operation allowlist, strict fields and bounded values | Transport limits, schema negotiation and comprehensive fuzz tests |
| Duplicate local mutations | Atomic owner/role/request-ID acknowledgement | Provider-specific idempotency and event reconciliation |
| Unsafe external action | Draft/metadata adapters do not execute tools, payments or tasks | Independently approved provider capabilities and trusted service interfaces |
| Privacy | Local owner scoping, explicit memory controls and payload-free telemetry | Encryption, retention and deletion guarantees across backups |
| Token disclosure | Separate dashboard read and ingest tokens | Secret rotation, SSO and authenticated gateway/TLS |
| External service trust | Explicitly configured read-only profiles | Controlled network egress, provider identity verification and vendor authorization |
| Uncontrolled learning | Review-only improvement records | Independent evaluation, change review, tested rollout and rollback |

The SQLite journey store contains plaintext local records. Mutation fingerprints and command results have no automatic retention policy. Expiry removes a memory record on read, not from backups. Therefore the reference is intentionally appropriate for **synthetic data only**, until production-grade privacy controls are independently verified.

### 13.2 Human review boundaries

A model may suggest a plan; it does not establish the user's consent, register a service as trusted, approve a transaction, record external proof of completion or deploy improvements. The local demo's synthetic operator decisions are for testing only. In a real application, a qualified host or trusted surface must verify the identity and action scope of the controlling human independently of the model.

### 13.3 Data minimization

Do not place personal information, passwords, query secrets, signed URLs, account numbers or payment instruments in prompts, example receipts, fixture data, event IDs or telemetry. The provider profiles are intended for deliberately configured test interfaces, not general-purpose automated interaction with arbitrary external services. No production claims should be based on a fixture returning a successful status.

## 14. Failure handling and system reliability

| Failure | Reference behavior | Future requirement |
|---|---|---|
| Unsupported operation or version | Reject request | Standardized version negotiation and error envelope |
| Incorrect fields or type | Reject and leave state unchanged | Interoperable error codes |
| Missing owner-local record | Reject | Authenticated tenant routing and reconciliation |
| Insufficient budget | Reject proposal | Provider-specific quote and settlement controls |
| Consent expires after proposal | Approval/completion fails | Upstream revocation and evidence verification |
| Duplicate unchanged mutation | Return previous acknowledgement | Distributed provider-level idempotency |
| Reused mutation ID with changed payload | Reject conflict | Conflict monitoring and bounded retention policy |
| Cancelled local proposal | Release local reservation | Independently verified provider cancellation workflow |
| Missing simulated completion evidence | Outcome is not verified | Trusted external receipt validation |
| Telemetry event replay | Detect duplicate event ID | Tenant-aware retention and outbox consistency |
| Worker transaction failure | Roll back metric updates and pending event acknowledgement | Distributed failure testing, monitoring and recovery |
| External adapter error | Return error instead of executing further action | Explicit provider-specific retry and failure contracts |
| Dashboard storage failure | API returns unavailable response | Alerting, health checks and verified operational runbooks |

The original engine provides atomic local storage operations. It does not guarantee exactly-once external effects. Distributed queues, networked services and real payment providers require separate failure handling, authority checks and reconciliation. Recovery remains a descriptive recommendation in this reference, not an execution engine.

## 15. Scalability and capacity planning

### 15.1 Illustrative future sizing

The following values are **hypothetical architecture planning assumptions**, not measured production performance:

| Assumption | Illustrative value |
|---|---|
| Active synthetic-equivalent journey goals per day | 100,000 |
| Average recorded operation events per journey | 20 |
| Aggregate events per day | 2,000,000 |
| Average ingestion rate | ~23.1 events/second |
| Example peak-to-average factor | 10× |
| Hypothetical peak ingestion | ~231.5 events/second |
| Assumed raw event storage footprint | 500 bytes/event |
| Hypothetical raw event data per day | ~1 GB (decimal) |
| Hypothetical raw event data for 30 days | ~30 GB (decimal), before indexes, replicas and backups |

These assumptions guide evaluation rather than proving that the current implementation achieves this scale. Real event sizes depend on database storage, indexes, timestamps, replication and retention. The reference uses simple small events, not arbitrary user context.

### 15.2 Production evolution

A production system could partition journey and telemetry data according to verified tenancy and journey ownership, use managed databases with tested migrations, and separate ingestion and aggregation services to independently scale load. Durable workflow orchestration, a transactional outbox, controlled event retention, aggregate analytics databases, policy evaluation, and operational tracing could be evaluated as future components.

Potential technologies for a future evaluated architecture include Temporal, Kafka, PostgreSQL journey persistence, ClickHouse, OpenTelemetry and Open Policy Agent. These are **design candidates**, not bundled or verified components of release 0.2.

### 15.3 Measurement plan

Measure aggregate ingestion throughput, processing lag, p95/p99 API latency, rejection rate, queue retry behavior and duplicate ID handling under controlled load. Test rollback, concurrent updates, identity separation, backup/restore and retention before any readiness claim. Provider adapters additionally need authorized integration contract tests; no distributed performance benchmark or live provider load test has been completed by this release.

## 16. Testing and validation status

### 16.1 Local validation

The 0.2 development environment recorded 39 test cases: 38 passed and one dedicated PostgreSQL contract test skipped. Test groups include:

| Test area | Covered behavior |
|---|---|
| Reference engine | Payload validation, role restrictions, consent expiry/revocation, budget limits, mutation conflict and replay, owner isolation, preferences, feedback, recovery, memory and improvement review |
| Scenario catalogue | All 20 synthetic journeys and 40 simulated outcomes |
| Provider profiles | Fixture response parsing, restricted discovery configuration, AP2 consistency and non-authorization results |
| MCP | Real in-memory official SDK server/client capability listing without invoking the fixture tool |
| Telemetry | Deduplication, conflicting IDs, typed event validation, concurrent local workers, deterministic fixture replay |
| HTTP dashboard | Authorization roles, aggregate metrics, static assets and health response |
| PostgreSQL | Dedicated database queue contract test exists but was skipped locally |

Additional local checks verified JavaScript syntax, YAML parsing of deployment/CI templates and Python wheel construction with packaged dashboard assets. No actual cluster was deployed.

Reproduce the local suite:

```sh
python -m unittest discover -s tests -v
python -m upaps.demo all
node --check upaps/web/dashboard.js
```

Tests requiring optional SDKs may skip when their dependency is absent. The PostgreSQL test requires a dedicated test database configuration and must never be pointed at a production database.

### 16.2 GitHub Actions

The project includes a conformance matrix and a dedicated PostgreSQL contract job in [.github/workflows/ci.yml](.github/workflows/ci.yml).

At the time of this README update, the observed hosted [0.2 workflow run](https://github.com/suhasagg/Universal-Personal-Agent-Protocol-Suite-UPAPS-/actions/runs/50340472588) had completed with failure; the available job logs did not identify the cause. The Python 3.11 and PostgreSQL jobs were reported failed, and the Python 3.12/3.13 matrix jobs were cancelled. Local passing tests do not establish passing hosted CI. See the linked workflow for current status and investigate the failed verification before a release claim.

## 17. Roadmap and production-readiness criteria

### Current milestone — 0.2 reference platform

- Fifteen protocol domains and all 26 reference operations.
- Machine-readable draft request schema.
- Local owner-scoped state and synthetic industry examples.
- Explicit provider draft/discovery/claim-review boundaries.
- Aggregate queue, worker, dashboard and private deployment templates.
- Regression tests with clear verification limitations.

### Next — protocol specification maturity

- Formalize state transition invariants, version negotiation and interoperable error semantics.
- Publish independent cross-language conformance vectors and complete SDK contract tests.
- Define privacy-preserving retention, deletion and user preference portability profiles.
- Independently review the draft with relevant community participants and maintainers.

### Next — trusted integration maturity

- Validate supported provider test endpoints with separately authorized credentials and versioned official specifications.
- Add provider-specific lifecycle reconciliation with genuine user approval and independently verified service evidence.
- Implement supported authentication profiles with reviewed identity and access controls.
- Demonstrate consumer-facing Muse support only if its official interfaces permit the integration.

### Next — infrastructure maturity

- Investigate hosted CI failure and achieve passing isolated PostgreSQL contract tests.
- Validate container and private Kubernetes deployment through reproducible integration runs.
- Add queue health, retention, backup/restore and realistic failure-mode tests.
- Distribute journey state only after transactional and ownership guarantees are preserved.

### Next — evaluation and application maturity

- Develop independent, reproducible evaluation datasets and outcome criteria.
- Validate that feedback and improvement proposals never weaken consent or operator authority.
- Extend reference applications with synthetic domain-specific constraints and separate authorized integration tests where available.
- Add privacy-reviewed aggregate journey reporting and benchmark infrastructure.

The project should not describe itself as production-ready, an official Muse extension, a full Poppy/MCP/A2A/AP2 implementation or a live commercial payment platform until the corresponding criteria have been met and independently verified.

## 18. Upstream standards and further reading

- [Personal Agent Protocol 1.0 specification](https://personalagentprotocol.org/docs/1.0/spec)
- [Sierra: Releasing Poppy 1.0](https://sierra.ai/blog/releasing-poppy)
- [Meta Model API Responses documentation](https://dev.meta.ai/docs/protocols/responses)
- [Meta Muse Code SDK](https://github.com/meta-models/muse-code-sdk)
- [Model Context Protocol Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [A2A Agent Card specification](https://a2a-protocol.org/latest/specification/agent-card/)
- [AP2 specification](https://ap2-protocol.org/ap2/specification/)
- [AP2 Checkout Mandate](https://ap2-protocol.org/ap2/checkout_mandate/)
- [AP2 Payment Mandate](https://ap2-protocol.org/ap2/payment_mandate/)

The upstream specifications remain authoritative for their wire formats and adoption requirements. UPAPS is an independent proposal intended for transparent experimentation, review and controlled interoperability research.

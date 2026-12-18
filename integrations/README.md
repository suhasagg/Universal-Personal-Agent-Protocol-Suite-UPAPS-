# Interoperability profiles (0.2)

UPAPS remains an independent draft. The following operator-driven interfaces are implemented. They complement existing standards; a successful fixture test is not a certification of a live provider.

| Profile | Implemented boundary | Verified here | Outside this release |
|---|---|---|---|
| Meta Muse Model API | One text checklist draft through the documented Responses endpoint | Injected request/response fixture | Consumer Muse integration, live credentials, tool calls |
| Poppy 1.0 | Read the configured well-known manifest and project organization/scopes | Fixture | OAuth, session, website/API transactions |
| MCP | Use official Python SDK to initialize a configured HTTPS server and list one page of tool names | Real in-memory SDK session; remote transport untested | Tool invocation, OAuth profile, paginated catalogue |
| A2A | Read a configured well-known Agent Card and project skill IDs | Fixture | Task sending, agent authentication, collaboration across providers |
| AP2 | Local closed checkout/payment claim consistency review against explicitly requested amount, currency and expiry | Synthetic decoded claims | Cryptographic/SD-JWT verification, trusted surface, payment processing |

## Operator-controlled API profile

Install optional dependencies with `python -m pip install '.[interop]'`. For a service you control or are authorized to use, configure the exact HTTPS endpoint as an environment variable. The profile never follows manifest/card-advertised endpoints or grants consent from metadata; for discovery it refuses redirects and requires explicit configuration of the canonical well-known URL. This is a deliberate restricted subset of Poppy redirect behavior, not full protocol conformance. The application must restrict network egress to approved hosts and must not accept model-generated URLs. Do not provide personal information, production credentials in prompts or private service metadata to untrusted operators.

### Muse planning adapter

Configure `MODEL_API_KEY` with your own authorized Model API key and optionally `UPAPS_MUSE_MODEL` (default `muse-spark-1.3`). Run `python -m upaps.adapters muse --confirm` and enter a non-sensitive draft planning goal. The adapter calls the documented API once with no tools and returns draft text. It does not run the plan. This is the **model API**, not access to Meta's consumer-facing Muse interface.

### Poppy / A2A discovery

Configure `UPAPS_POPPY_MANIFEST_URL` to your authorized company's exact HTTPS `/.well-known/poppy.json` URL and run `python -m upaps.adapters poppy --confirm`. Configure `UPAPS_A2A_CARD_URL` to your authorized agent's exact HTTPS `/.well-known/agent-card.json` URL and run `python -m upaps.adapters a2a --confirm`. The returned metadata is descriptive only, not evidence of authentication, identity verification or consent.

### MCP capability catalogue

Configure `UPAPS_MCP_ENDPOINT` to an authorized HTTPS Streamable HTTP MCP endpoint and run `python -m upaps.adapters mcp --confirm`. The pinned SDK negotiates a session and lists a single page of capabilities without invoking tools. The current example does not implement provider-specific OAuth; use an approved test server. Production networking requires controlled egress, DNS and proxy policy and independently verified credentials.

### AP2 claim review

`upaps.adapters.ap2_review` checks the versioned claim types, expiry, SHA-256 checkout binding and expected amount/currency for decoded claims, returning an explicit non-authorization result. The method does not prove a signature, issuer, credential ownership or actual user approval. Use synthetic fixtures only. A production AP2 implementation requires a trusted surface, standards-compliant signature and credential verification and a participating merchant/payment-provider sandbox. Never treat consistency as financial authorization.

## References

- [Meta Model API Responses](https://dev.meta.ai/docs/protocols/responses)
- [Personal Agent Protocol 1.0](https://personalagentprotocol.org/docs/1.0/spec)
- [MCP Python SDK](https://github.com/modelcontextprotocol/python-sdk)
- [A2A Agent Discovery](https://a2a-protocol.org/latest/specification/agent-card/)
- [AP2 specification](https://ap2-protocol.org/ap2/specification/)
- [AP2 Checkout Mandate](https://ap2-protocol.org/ap2/checkout_mandate/)
- [AP2 Payment Mandate](https://ap2-protocol.org/ap2/payment_mandate/)

These links are the authoritative upstream specifications. Live testing remains the responsibility of the authorized operator and must not be confused with local contract validation.

To inspect a local synthetic AP2 fixture from the command line, use `python -m upaps.adapters ap2 --confirm --claims-file path/to/synthetic.json --currency INR --amount-minor 1000`. The file must contain checkout and payment decoded-claim objects with future expiry. A successful result still explicitly states that payment is neither authorized nor submitted.

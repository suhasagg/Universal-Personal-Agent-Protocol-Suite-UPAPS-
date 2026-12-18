# Integration boundaries

UPAPS is an independent draft and makes no claim of official endorsement or compatibility certification. Consumer-facing Meta Muse and Muse Code are distinct surfaces. No live API credentials or network adapters are included.

- **Poppy / Personal Agent Protocol:** retain its discovery, identity, OAuth and service authorization mechanisms. A future adapter would map explicitly authorized service capabilities to local journey step descriptions; do not bypass service controls or treat local trust fixtures as verification.
- **Muse:** use a supported product interface only. A model API integration may offer plan suggestions, but the application must validate them deterministically and require separate approval. No model call or Muse connection has been tested here.
- **MCP / A2A:** potential mapping of approved capability descriptions and task status. This draft does not implement their wire protocols.
- **AP2:** potential future payment authorization integration. The simulator does not process payments, store card details or initiate transactions.

The Python local client runs the reference engine in-process. Go and TypeScript files are envelope construction examples, not full clients or live integrations. Production adapters should be separate services, independently tested against versioned official specifications, with scoped credentials, consent enforcement and auditable human approval.

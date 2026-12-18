"""Operator-driven interoperability clients. No tool execution or payment submission.

Network calls must be initiated explicitly by an operator, not by model-generated
messages. Configure URLs only for services you are authorized to use.
"""
from __future__ import annotations
import argparse
import asyncio
import json
import os
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from dataclasses import dataclass
from typing import Any, Callable
from pathlib import Path

MAX_BODY = 1_048_576
MUSE_ENDPOINT = "https://api.meta.ai/v1/responses"

class AdapterError(ValueError):
    pass

def check(condition: bool, message: str):
    if not condition:
        raise AdapterError(message)

def https_endpoint(url: str, path: str | None = None) -> str:
    check(isinstance(url, str) and len(url) <= 2048, "invalid configured URL")
    try:
        parsed = urlsplit(url)
    except ValueError:
        raise AdapterError("invalid configured URL") from None
    check(parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username
          and not parsed.password and not parsed.fragment and not parsed.query,
          "explicit HTTPS endpoint required")
    if path is not None:
        check(parsed.path == path, "unexpected discovery path")
    return url

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise AdapterError("redirect requires independent operator configuration")

def json_http(method: str, url: str, headers: dict, body: dict | None) -> dict:
    """One bounded request, no redirects or implicit proxies."""
    https_endpoint(url)
    raw = None if body is None else json.dumps(body, allow_nan=False).encode()
    if raw is not None:
        check(len(raw) <= MAX_BODY, "request too large")
    request = urllib.request.Request(url, data=raw, method=method,
                                     headers={"Accept":"application/json", **headers})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=15) as response:
            check(response.headers.get_content_type() == "application/json", "unexpected response type")
            content = response.read(MAX_BODY + 1)
        check(len(content) <= MAX_BODY, "response too large")
        result = json.loads(content)
        check(isinstance(result, dict), "expected object")
        return result
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError):
        raise AdapterError("configured service request failed") from None

Transport = Callable[[str, str, dict, dict | None], dict]

def object_value(value: Any, label: str) -> dict:
    check(isinstance(value, dict), f"invalid {label}")
    return value

def short_text(value: Any, label: str, maximum: int=4096) -> str:
    check(isinstance(value, str) and 0 < len(value) <= maximum, f"invalid {label}")
    return value

def text_list(value: Any, label: str, maximum: int=100) -> list:
    check(isinstance(value, list) and len(value) <= maximum, f"invalid {label}")
    return [short_text(x, label, 256) for x in value]

@dataclass(frozen=True)
class MusePlanner:
    api_key: str
    model: str = "muse-spark-1.3"
    transport: Transport = json_http

    def suggest(self, goal: str) -> dict:
        short_text(goal, "goal", 2000)
        check(bool(self.api_key), "operator API key required")
        check(self.model.startswith("muse-"), "configured Muse model required")
        result = self.transport("POST", MUSE_ENDPOINT,
            {"Authorization": "Bearer " + self.api_key, "Content-Type": "application/json"},
            {"model": self.model, "input": "Draft a short, non-executing checklist for this goal. "
             "Do not call services or claim to complete actions. Goal: " + goal})
        # Only final output text; never interpret generated tool instructions.
        output = []
        result = object_value(result, "response")
        messages = result.get("output", [])
        check(isinstance(messages, list) and len(messages) <= 100, "invalid output")
        for item in messages:
            if not isinstance(item, dict) or item.get("type") != "message":
                continue
            parts = item.get("content", [])
            check(isinstance(parts, list) and len(parts) <= 100, "invalid message content")
            for part in parts:
                if isinstance(part, dict) and part.get("type") == "output_text":
                    output.append(short_text(part.get("text"), "output", 16000))
        check(bool(output), "no final text in response")
        return {"provider": "meta-model-api", "status": "draft", "text": "\n".join(output)[:16000]}

@dataclass(frozen=True)
class PoppyDiscovery:
    manifest_url: str
    transport: Transport = json_http

    def discover(self) -> dict:
        url = https_endpoint(self.manifest_url, "/.well-known/poppy.json")
        data = object_value(self.transport("GET", url, {}, None), "manifest")
        check(data.get("protocol_version") == "1.0", "unsupported Poppy version")
        organization = object_value(data.get("organization"), "organization")
        auth = object_value(data.get("auth", {}), "auth")
        scopes = object_value(auth.get("scopes", {}), "scopes")
        check(len(scopes) <= 100, "too many scopes")
        # Metadata only. The manifest does not grant consent, establish trust,
        # or authorize following any URL contained in it.
        return {"protocol": "poppy", "version": "1.0",
                "name": short_text(organization.get("name"), "organization name", 256),
                "domain": short_text(organization.get("domain"), "organization domain", 256),
                "scope_names": sorted(short_text(k, "scope", 256) for k in scopes),
                "authorization": "not-established"}

@dataclass(frozen=True)
class A2ADiscovery:
    card_url: str
    transport: Transport = json_http

    def discover(self) -> dict:
        url = https_endpoint(self.card_url, "/.well-known/agent-card.json")
        card = object_value(self.transport("GET", url, {}, None), "agent card")
        skills = card.get("skills", [])
        check(isinstance(skills, list) and len(skills) <= 100, "invalid skills")
        # Do not connect to card-declared service interfaces or execute tasks.
        return {"protocol": "a2a", "name": short_text(card.get("name"), "agent name", 256),
                "skills": [short_text(object_value(s, "skill").get("id"), "skill ID", 256) for s in skills],
                "authorization": "not-established"}

async def mcp_catalog_session(session) -> dict:
    """Read one capability page from an initialized MCP SDK session."""
    listing = await session.list_tools()
    return {"protocol": "mcp", "tools": text_list([t.name for t in listing.tools], "tool"),
            "truncated": bool(listing.nextCursor), "authorization": "not-established"}

async def mcp_catalog(endpoint: str) -> dict:
    """Use pinned SDK for authorized server initialization and capability listing only."""
    https_endpoint(endpoint)
    try:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamablehttp_client
        import httpx
    except ImportError:
        raise AdapterError("install the optional interoperability dependency") from None

    def client_factory(headers=None, timeout=None, auth=None):
        return httpx.AsyncClient(headers=headers, timeout=timeout, auth=auth,
                                 follow_redirects=False, trust_env=False)
    async with asyncio.timeout(30):
        async with streamablehttp_client(endpoint, timeout=10, sse_read_timeout=10,
                                         terminate_on_close=False,
                                         httpx_client_factory=client_factory) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                # A single page; never call a discovered tool.
                return await mcp_catalog_session(session)

def ap2_review(checkout_claims: dict, payment_claims: dict, *, approved_currency: str,
               approved_minor: int, now: int | None = None) -> dict:
    """Offline AP2 claim consistency review, NOT signature or authorization verification.

    Input should contain only redacted, decoded claims supplied by a trusted surface.
    This helper never accepts payment credentials or submits a payment.
    """
    from base64 import urlsafe_b64encode
    from hashlib import sha256
    now = int(time.time()) if now is None else now
    checkout_claims = object_value(checkout_claims, "checkout claims")
    payment_claims = object_value(payment_claims, "payment claims")
    check(checkout_claims.get("vct") == "mandate.checkout.1", "closed checkout claim required")
    check(payment_claims.get("vct") == "mandate.payment.1", "closed payment claim required")
    for claim in (checkout_claims, payment_claims):
        check(type(claim.get("exp")) is int and claim["exp"] > now, "expired or missing expiry")
    # Hash binding only; the token is not decoded, stored or trusted.
    checkout_jwt = short_text(checkout_claims.get("checkout_jwt"), "checkout JWT", 16384)
    binding = urlsafe_b64encode(sha256(checkout_jwt.encode()).digest()).decode().rstrip("=")
    check(checkout_claims.get("_sd_alg", "sha-256") == "sha-256", "unsupported review hash")
    check(payment_claims.get("_sd_alg", "sha-256") == "sha-256", "unsupported review hash")
    check(checkout_claims.get("checkout_hash") == binding == payment_claims.get("transaction_id"),
          "checkout and payment binding mismatch")
    amount = object_value(payment_claims.get("payment_amount"), "payment amount")
    check(type(approved_minor) is int and approved_minor > 0 and type(amount.get("amount")) is int,
          "invalid amount")
    check(isinstance(approved_currency, str) and len(approved_currency) == 3
          and approved_currency.isascii() and approved_currency.isalpha() and approved_currency.isupper(),
          "invalid currency")
    check(amount["amount"] == approved_minor and amount.get("currency") == approved_currency,
          "amount or currency differs from review request")
    return {"protocol": "ap2", "consistent": True, "signature_verified": False,
            "payment_authorized": False, "payment_submitted": False,
            "status": "trusted-surface-verification-required"}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=["muse","poppy","a2a","mcp","ap2"])
    parser.add_argument("--claims-file", type=Path, help="Synthetic decoded AP2 claim fixture")
    parser.add_argument("--currency")
    parser.add_argument("--amount-minor", type=int)
    parser.add_argument("--confirm", action="store_true", help="Confirm use of the configured service")
    args = parser.parse_args()
    if not args.confirm:
        parser.error("explicit operator confirmation is required")
    try:
        if args.provider == "muse":
            goal = input("Non-sensitive goal: ")
            result = MusePlanner(os.environ["MODEL_API_KEY"], os.getenv("UPAPS_MUSE_MODEL", "muse-spark-1.3")).suggest(goal)
        elif args.provider == "poppy":
            result = PoppyDiscovery(os.environ["UPAPS_POPPY_MANIFEST_URL"]).discover()
        elif args.provider == "a2a":
            result = A2ADiscovery(os.environ["UPAPS_A2A_CARD_URL"]).discover()
        elif args.provider == "mcp":
            result = asyncio.run(mcp_catalog(os.environ["UPAPS_MCP_ENDPOINT"]))
        else:
            check(args.claims_file is not None, "synthetic claims file required")
            with args.claims_file.open("rb") as handle:
                raw=handle.read(MAX_BODY+1)
            check(len(raw)<=MAX_BODY,"fixture too large")
            claims=object_value(json.loads(raw), "fixture")
            result=ap2_review(claims["checkout"],claims["payment"],
                              approved_currency=args.currency,approved_minor=args.amount_minor)
        print(json.dumps(result, indent=2))
    except Exception:
        parser.exit(1, "Integration unavailable or configuration rejected. Check authorized service settings.\n")

if __name__ == "__main__":
    main()

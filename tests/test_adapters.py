import base64
import hashlib
import importlib.util
import unittest

from upaps.adapters import (AdapterError, A2ADiscovery, MusePlanner, PoppyDiscovery,
                            ap2_review, https_endpoint, mcp_catalog_session)

class FixtureTransport:
    def __init__(self, response):
        self.response=response
        self.calls=[]
    def __call__(self, *args):
        self.calls.append(args)
        return self.response

class AdapterTests(unittest.TestCase):
    def test_muse_request_and_response(self):
        t=FixtureTransport({"output":[{"type":"reasoning"},{"type":"message","content":[{"type":"output_text","text":"Draft checklist"}]}]})
        result=MusePlanner("test-only",transport=t).suggest("Plan a trip")
        self.assertEqual(result["status"],"draft")
        self.assertEqual(result["text"],"Draft checklist")
        method,url,headers,body=t.calls[0]
        self.assertEqual(method,"POST")
        self.assertEqual(url,"https://api.meta.ai/v1/responses")
        self.assertNotIn("tools",body)
        self.assertNotIn("test-only",str(result))
    def test_muse_rejects_no_message(self):
        with self.assertRaises(AdapterError):
            MusePlanner("test-only",transport=FixtureTransport({"output":[]})).suggest("test")
    def test_poppy_metadata_no_follow(self):
        t=FixtureTransport({"protocol_version":"1.0","organization":{"name":"Example","domain":"example.test"},
                            "auth":{"scopes":{"orders:read":"description"}},"untrusted_endpoint":"https://example.test/api"})
        r=PoppyDiscovery("https://example.test/.well-known/poppy.json",t).discover()
        self.assertEqual(r["scope_names"],["orders:read"])
        self.assertEqual(len(t.calls),1)
        self.assertEqual(r["authorization"],"not-established")
        self.assertNotIn("untrusted_endpoint",r)
    def test_poppy_version_rejected(self):
        with self.assertRaises(AdapterError):
            PoppyDiscovery("https://example.test/.well-known/poppy.json",FixtureTransport({"protocol_version":"2.0"})).discover()
    def test_a2a_metadata(self):
        t=FixtureTransport({"name":"Fixture agent","skills":[{"id":"review"}],"url":"https://example.test/action"})
        r=A2ADiscovery("https://example.test/.well-known/agent-card.json",t).discover()
        self.assertEqual(r["skills"],["review"])
        self.assertEqual(len(t.calls),1)
    def test_config_rejects_invalid_urls(self):
        for url in ("http://example.test", "https://user:pass@example.test","https://example.test/?q=x",
                    "https://example.test/#x","file:///tmp/foo"):
            with self.subTest(url=url), self.assertRaises(AdapterError):
                https_endpoint(url)
    def test_poppy_path(self):
        with self.assertRaises(AdapterError):
            PoppyDiscovery("https://example.test/elsewhere",FixtureTransport({})).discover()
    def claims(self):
        jwt="dummy.synthetic.value"
        digest=base64.urlsafe_b64encode(hashlib.sha256(jwt.encode()).digest()).decode().rstrip("=")
        return ({"vct":"mandate.checkout.1","checkout_jwt":jwt,"checkout_hash":digest,"exp":200},
                {"vct":"mandate.payment.1","transaction_id":digest,"payment_amount":{"currency":"INR","amount":1000},"exp":200})
    def test_ap2_consistency_not_authorization(self):
        c,p=self.claims()
        r=ap2_review(c,p,approved_currency="INR",approved_minor=1000,now=100)
        self.assertTrue(r["consistent"])
        self.assertFalse(r["signature_verified"])
        self.assertFalse(r["payment_authorized"])
        self.assertFalse(r["payment_submitted"])
    def test_ap2_binding_mismatch(self):
        c,p=self.claims()
        p["transaction_id"]="other"
        with self.assertRaises(AdapterError):
            ap2_review(c,p,approved_currency="INR",approved_minor=1000,now=100)
    def test_ap2_amount_and_expiry(self):
        c,p=self.claims()
        for amount,now in ((500,100),(1000,200),(True,100)):
            with self.subTest(amount=amount,now=now),self.assertRaises(AdapterError):
                ap2_review(c,p,approved_currency="INR",approved_minor=amount,now=now)

@unittest.skipUnless(importlib.util.find_spec("mcp"),"optional MCP SDK unavailable")
class MCPContractTest(unittest.IsolatedAsyncioTestCase):
    async def test_real_sdk_in_memory_capability_list(self):
        from mcp.server.fastmcp import FastMCP
        from mcp.shared.memory import create_connected_server_and_client_session
        server=FastMCP("fixture")
        @server.tool()
        def fixture_tool() -> str:
            raise AssertionError("catalog must never execute a tool")
        async with create_connected_server_and_client_session(server) as session:
            result=await mcp_catalog_session(session)
            self.assertEqual(result["tools"],["fixture_tool"])
            self.assertEqual(result["authorization"],"not-established")

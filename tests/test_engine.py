import tempfile
import unittest
from pathlib import Path
from upaps import Engine, Principal, ProtocolError
from upaps.demo import LocalClient, SCENARIOS, run

class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.now = 1_800_000_000
        self.e = Engine(clock=lambda: self.now)
        self.a = LocalClient(self.e, Principal("alice"))
        self.h = LocalClient(self.e, Principal("alice", "human"))
        self.b = LocalClient(self.e, Principal("bob"))
    def tearDown(self):
        self.e.close()
    def plan(self, amount=1000):
        return self.a.call("journey.plan", {"goal":"trip","budget_minor":amount,"currency":"INR","steps":["hotel"]})
    def grant(self):
        self.h.call("trust.register", {"service":"hotel","verified":True})
        self.h.call("consent.grant", {"service":"hotel","action":"purchase","expires_at":self.now+10})
    def propose(self, amount=100, key=None):
        j = self.plan()
        self.grant()
        return self.a.call("transaction.propose", {"journey":j["id"],"service":"hotel","amount_minor":amount}, key)
    def test_journey_validation(self):
        with self.assertRaises(ProtocolError):
            self.plan(-1)
        with self.assertRaises(ProtocolError):
            self.plan(True)
        self.assertEqual(self.plan()["reserved_minor"],0)
    def test_unknown_field(self):
        with self.assertRaises(ProtocolError):
            self.a.call("safety.check", {"service":"hotel","action":"purchase","role":"human"})
    def test_trust_only_human(self):
        with self.assertRaises(ProtocolError):
            self.a.call("trust.register", {"service":"hotel","verified":True})
        self.assertFalse(self.a.call("trust.check", {"service":"hotel"})["verified"])
    def test_consent_requires_trust(self):
        with self.assertRaises(ProtocolError):
            self.h.call("consent.grant", {"service":"hotel","action":"purchase","expires_at":self.now+10})
    def test_consent_expiry_revocation(self):
        self.grant()
        self.assertTrue(self.a.call("safety.check", {"service":"hotel","action":"purchase"}, "read")["allowed"])
        self.now += 10
        self.assertFalse(self.a.call("safety.check", {"service":"hotel","action":"purchase"}, "read")["allowed"])
        self.grant()
        self.h.call("consent.revoke", {"service":"hotel","action":"purchase"})
        self.assertFalse(self.a.call("safety.check", {"service":"hotel","action":"purchase"})["allowed"])
    def test_transaction_approval_and_receipt(self):
        t=self.propose()
        with self.assertRaises(ProtocolError):
            self.a.call("transaction.approve", {"transaction":t["id"]})
        with self.assertRaises(ProtocolError):
            self.h.call("transaction.complete", {"transaction":t["id"],"receipt":"local"})
        self.h.call("transaction.approve", {"transaction":t["id"]})
        self.assertFalse(self.a.call("outcome.verify", {"transaction":t["id"]})["verified"])
        self.h.call("transaction.complete", {"transaction":t["id"],"receipt":"local"})
        self.assertTrue(self.a.call("outcome.verify", {"transaction":t["id"]})["verified"])
    def test_revoked_consent_before_completion(self):
        t=self.propose()
        self.h.call("transaction.approve", {"transaction":t["id"]})
        self.h.call("consent.revoke", {"service":"hotel","action":"purchase"})
        with self.assertRaises(ProtocolError):
            self.h.call("transaction.complete", {"transaction":t["id"],"receipt":"local"})
    def test_budget_and_cancellation(self):
        j=self.plan(100)
        self.grant()
        payload={"journey":j["id"],"service":"hotel","amount_minor":100}
        t=self.a.call("transaction.propose", payload)
        with self.assertRaises(ProtocolError):
            self.a.call("transaction.propose", payload)
        self.h.call("transaction.cancel", {"transaction":t["id"]})
        self.assertEqual(self.a.call("transaction.propose", payload)["state"],"PROPOSED")
    def test_idempotency_and_conflict(self):
        j=self.plan(100)
        self.grant()
        payload={"journey":j["id"],"service":"hotel","amount_minor":100}
        a=self.a.call("transaction.propose", payload,"same")
        b=self.a.call("transaction.propose", payload,"same")
        self.assertEqual(a,b)
        with self.assertRaises(ProtocolError):
            self.a.call("transaction.propose",{**payload,"amount_minor":99},"same")
        self.assertEqual(self.a.call("observability.summary",{})["counts"]["transaction.propose"],1)
    def test_tenant_isolation(self):
        t=self.propose()
        with self.assertRaises(ProtocolError):
            self.b.call("outcome.verify", {"transaction":t["id"]})
        self.assertFalse(self.b.call("trust.check",{"service":"hotel"})["verified"])
    def test_negotiation(self):
        offers=[{"service":"a","amount_minor":11,"currency":"INR"},
                {"service":"b","amount_minor":5,"currency":"INR"},
                {"service":"c","amount_minor":1,"currency":"USD"}]
        r=self.a.call("negotiation.compare",{"offers":offers,"budget_minor":10,"currency":"INR"})
        self.assertEqual([o["service"] for o in r["offers"]],["b"])
    def test_preferences(self):
        self.h.call("preference.set",{"key":"seat","value":"aisle"})
        self.assertEqual(self.a.call("preference.get",{"key":"seat"})["record"]["value"],"aisle")
        self.assertIsNone(self.b.call("preference.get",{"key":"seat"})["record"])
    def test_subscription(self):
        p={"subscription":"s","renewal_at":self.now+30,"amount_minor":10,"currency":"INR"}
        self.a.call("subscription.track",p)
        with self.assertRaises(ProtocolError):
            self.a.call("subscription.cancel",{"subscription":"s"})
        self.assertEqual(self.h.call("subscription.cancel",{"subscription":"s"})["state"],"CANCELLED_LOCAL")
    def test_collaboration(self):
        j=self.plan()
        t=self.a.call("collaboration.assign",{"journey":j["id"],"task":"review","participant":"local"})
        self.assertEqual(self.h.call("collaboration.finish",{"task":t["id"]})["state"],"FINISHED")
    def test_feedback(self):
        j=self.plan()
        p={"journey":j["id"],"rating":6,"comment":"test"}
        with self.assertRaises(ProtocolError):
            self.h.call("feedback.record",p)
        self.assertEqual(self.h.call("feedback.record",{**p,"rating":5})["rating"],5)
    def test_memory_expiry_and_delete(self):
        self.h.call("memory.put",{"key":"k","value":"sample","expires_at":self.now+1})
        self.assertEqual(self.a.call("memory.get",{"key":"k"},"read")["record"]["value"],"sample")
        self.now += 1
        self.assertIsNone(self.a.call("memory.get",{"key":"k"},"read")["record"])
        self.h.call("memory.put",{"key":"k","value":"sample","expires_at":self.now+10})
        self.h.call("memory.delete",{"key":"k"})
        self.assertIsNone(self.a.call("memory.get",{"key":"k"})["record"])
    def test_recovery_read_only(self):
        t=self.propose()
        self.assertEqual(self.a.call("recovery.review",{"transaction":t["id"]})["recommendation"],"review_or_cancel")
    def test_improvement_manual_review(self):
        p=self.a.call("improvement.propose",{"description":"change","baseline":80,"candidate":90})
        with self.assertRaises(ProtocolError):
            self.a.call("improvement.review",{"proposal":p["id"],"accept":True})
        self.assertEqual(self.h.call("improvement.review",{"proposal":p["id"],"accept":True})["state"],"APPROVED_FOR_MANUAL_REVIEW")
    def test_no_regression_approval(self):
        p=self.a.call("improvement.propose",{"description":"change","baseline":90,"candidate":80})
        with self.assertRaises(ProtocolError):
            self.h.call("improvement.review",{"proposal":p["id"],"accept":True})
    def test_all_scenarios(self):
        for name in SCENARIOS:
            with self.subTest(name=name):
                r=run(name)
                self.assertTrue(r["simulation"])
                self.assertEqual(len(r["outcomes"]),2)
                self.assertTrue(all(x["verified"] for x in r["outcomes"]))
    def test_durable_idempotency_after_reopen(self):
        with tempfile.TemporaryDirectory() as d:
            path=str(Path(d)/"test.db")
            e=Engine(path)
            p={"goal":"test","budget_minor":10,"currency":"INR","steps":["test"]}
            a=LocalClient(e,Principal("a")).call("journey.plan",p,"same")
            e.close()
            e=Engine(path)
            try:
                self.assertEqual(a,LocalClient(e,Principal("a")).call("journey.plan",p,"same"))
            finally:
                e.close()

if __name__ == "__main__":
    unittest.main()

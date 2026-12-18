"""Local, deterministic protocol reference. No networking or live actions."""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import sqlite3
import time
import uuid
from typing import Any

class ProtocolError(ValueError):
    """Invalid input, authorization, or state transition."""

@dataclass(frozen=True)
class Principal:
    # The embedding application's authenticated identity, not request data.
    user: str
    role: str = "agent"

def canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

def require(condition: bool, message: str) -> None:
    if not condition:
        raise ProtocolError(message)

def string(value: Any, name: str, limit: int = 256) -> str:
    require(isinstance(value, str) and 0 < len(value) <= limit, f"invalid {name}")
    return value

def integer(value: Any, name: str, minimum: int = 0, maximum: int = 10**12) -> int:
    require(type(value) is int and minimum <= value <= maximum, f"invalid {name}")
    return value

def boolean(value: Any, name: str) -> bool:
    require(type(value) is bool, f"invalid {name}")
    return value

def obj(value: Any, name: str) -> dict:
    require(isinstance(value, dict), f"invalid {name}")
    require(len(canonical(value)) <= 16_384, f"{name} too large")
    return value

def items(value: Any, name: str, maximum: int = 100) -> list:
    require(isinstance(value, list) and len(value) <= maximum, f"invalid {name}")
    return value

# Each operation has a strict payload shape. Unknown fields are rejected.
FIELDS = {
    "journey.plan": ("goal", "budget_minor", "currency", "steps"),
    "trust.register": ("service", "verified"),
    "trust.check": ("service",),
    "consent.grant": ("service", "action", "expires_at"),
    "consent.revoke": ("service", "action"),
    "transaction.propose": ("journey", "service", "amount_minor"),
    "transaction.approve": ("transaction",),
    "transaction.cancel": ("transaction",),
    "transaction.complete": ("transaction", "receipt"),
    "negotiation.compare": ("offers", "budget_minor", "currency"),
    "preference.set": ("key", "value"),
    "preference.get": ("key",),
    "outcome.verify": ("transaction",),
    "subscription.track": ("subscription", "renewal_at", "amount_minor", "currency"),
    "subscription.cancel": ("subscription",),
    "collaboration.assign": ("journey", "task", "participant"),
    "collaboration.finish": ("task",),
    "feedback.record": ("journey", "rating", "comment"),
    "safety.check": ("service", "action"),
    "observability.summary": (),
    "memory.put": ("key", "value", "expires_at"),
    "memory.get": ("key",),
    "memory.delete": ("key",),
    "recovery.review": ("transaction",),
    "improvement.propose": ("description", "baseline", "candidate"),
    "improvement.review": ("proposal", "accept"),
}
HUMAN_ONLY = {
    "trust.register", "consent.grant", "consent.revoke", "transaction.approve",
    "transaction.cancel", "transaction.complete", "preference.set",
    "subscription.cancel", "collaboration.finish", "feedback.record",
    "memory.put", "memory.delete", "improvement.review",
}
ACTIONS = {"purchase", "read", "book", "cancel"}
READ_ONLY = {"trust.check", "negotiation.compare", "preference.get", "outcome.verify",
             "safety.check", "observability.summary", "memory.get", "recovery.review"}

class Engine:
    """Single-process SQLite reference. A caller must establish Principal independently."""
    def __init__(self, path: str = ":memory:", clock=time.time):
        self.db = sqlite3.connect(path, isolation_level=None)
        self.clock = clock
        self.db.executescript("""
        PRAGMA foreign_keys=ON;
        PRAGMA busy_timeout=5000;
        CREATE TABLE IF NOT EXISTS records(
          owner TEXT NOT NULL, kind TEXT NOT NULL, key TEXT NOT NULL, data TEXT NOT NULL,
          PRIMARY KEY(owner,kind,key)
        );
        CREATE TABLE IF NOT EXISTS requests(
          owner TEXT NOT NULL, role TEXT NOT NULL, id TEXT NOT NULL,
          fingerprint TEXT NOT NULL, response TEXT NOT NULL,
          PRIMARY KEY(owner,role,id)
        );
        CREATE TABLE IF NOT EXISTS events(
          seq INTEGER PRIMARY KEY AUTOINCREMENT, owner TEXT NOT NULL,
          operation TEXT NOT NULL, at INTEGER NOT NULL
        );
        """)
    def close(self):
        self.db.close()

    def _put(self, owner, kind, key, value):
        self.db.execute(
            "INSERT INTO records VALUES(?,?,?,?) ON CONFLICT(owner,kind,key) DO UPDATE SET data=excluded.data",
            (owner, kind, key, canonical(value)),
        )

    def _get(self, owner, kind, key, default=None):
        row = self.db.execute("SELECT data FROM records WHERE owner=? AND kind=? AND key=?",
                              (owner, kind, key)).fetchone()
        return json.loads(row[0]) if row else default

    def _need(self, owner, kind, key):
        value = self._get(owner, kind, string(key, kind))
        require(value is not None, f"{kind} not found")
        return value

    def _delete(self, owner, kind, key):
        self.db.execute("DELETE FROM records WHERE owner=? AND kind=? AND key=?",
                        (owner, kind, key))
    def _id(self):
        return uuid.uuid4().hex

    def execute(self, principal: Principal, request: dict) -> dict:
        require(isinstance(principal, Principal), "principal required")
        owner = string(principal.user, "principal")
        require(principal.role in {"human", "agent"}, "invalid role")
        obj(request, "request")
        require(set(request) == {"version", "id", "operation", "payload"}, "invalid envelope")
        require(request["version"] == "0.1", "unsupported version")
        request_id = string(request["id"], "request id")
        op = string(request["operation"], "operation")
        require(op in FIELDS, "unknown operation")
        p = obj(request["payload"], "payload")
        require(set(p) == set(FIELDS[op]), "incorrect payload fields")
        require(op not in HUMAN_ONLY or principal.role == "human", "human action required")
        digest = hashlib.sha256(canonical(request).encode()).hexdigest()
        self.db.execute("BEGIN IMMEDIATE")
        try:
            row = None if op in READ_ONLY else self.db.execute("SELECT fingerprint,response FROM requests WHERE owner=? AND role=? AND id=?",
                                  (owner, principal.role, request_id)).fetchone()
            if row:
                require(row[0] == digest, "idempotency conflict")
                self.db.execute("COMMIT")
                return json.loads(row[1])
            result = self._dispatch(owner, op, p)
            response = {"version": "0.1", "id": request_id, "result": result}
            self.db.execute("INSERT INTO events(owner,operation,at) VALUES(?,?,?)", (owner, op, int(self.clock())))
            if op not in READ_ONLY:
                self.db.execute("INSERT INTO requests VALUES(?,?,?,?,?)",
                                (owner, principal.role, request_id, digest, canonical(response)))
            self.db.execute("COMMIT")
            return response
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def _allowed(self, owner, service, action):
        service = string(service, "service")
        require(action in ACTIONS, "unknown action")
        trusted = self._get(owner, "trust", service, {}).get("verified") is True
        grant = self._get(owner, "consent", canonical([service, action]), {})
        return trusted and grant.get("expires_at", 0) > int(self.clock())

    def _dispatch(self, u, op, p):
        now = int(self.clock())
        if op == "journey.plan":
            steps = items(p["steps"], "steps", 50)
            require(bool(steps), "empty steps")
            result = {"id": self._id(), "goal": string(p["goal"], "goal"),
                      "budget_minor": integer(p["budget_minor"], "budget"), "currency": self._currency(p["currency"]),
                      "steps": [string(x, "step") for x in steps], "reserved_minor": 0}
            self._put(u, "journey", result["id"], result)
            return result
        if op.startswith("trust."):
            service = string(p["service"], "service")
            if op == "trust.register":
                self._put(u, "trust", service, {"verified": boolean(p["verified"], "verified")})
            return {"service": service, "verified": self._get(u, "trust", service, {}).get("verified", False)}
        if op.startswith("consent."):
            service = string(p["service"], "service")
            action = string(p["action"], "action")
            require(action in ACTIONS, "unknown action")
            key = canonical([service, action])
            if op == "consent.grant":
                expires = integer(p["expires_at"], "expiry", now + 1, now + 31_536_000)
                require(self._get(u, "trust", service, {}).get("verified") is True, "untrusted service")
                self._put(u, "consent", key, {"expires_at": expires})
            else:
                self._delete(u, "consent", key)
            return {"service": service, "action": action, "allowed": self._allowed(u, service, action)}
        if op == "transaction.propose":
            journey = self._need(u, "journey", p["journey"])
            service = string(p["service"], "service")
            amount = integer(p["amount_minor"], "amount", 1)
            require(self._allowed(u, service, "purchase"), "consent and trusted service required")
            require(amount <= journey["budget_minor"] - journey["reserved_minor"], "budget exceeded")
            t = {"id": self._id(), "journey": journey["id"], "service": service,
                 "amount_minor": amount, "currency": journey["currency"], "state": "PROPOSED", "simulation": True}
            journey["reserved_minor"] += amount
            self._put(u, "journey", journey["id"], journey)
            self._put(u, "transaction", t["id"], t)
            return t
        if op.startswith("transaction."):
            t = self._need(u, "transaction", p["transaction"])
            if op == "transaction.approve":
                require(t["state"] == "PROPOSED", "not proposed")
                require(self._allowed(u, t["service"], "purchase"), "consent unavailable")
                t["state"] = "APPROVED"
            elif op == "transaction.complete":
                require(t["state"] == "APPROVED", "not approved")
                require(self._allowed(u, t["service"], "purchase"), "consent unavailable")
                t["receipt"] = string(p["receipt"], "simulation receipt")
                t["state"] = "COMPLETED"
            else:
                require(t["state"] in {"PROPOSED", "APPROVED"}, "cannot cancel")
                j = self._need(u, "journey", t["journey"])
                j["reserved_minor"] -= t["amount_minor"]
                t["state"] = "CANCELLED"
                self._put(u, "journey", j["id"], j)
            self._put(u, "transaction", t["id"], t)
            return t
        if op == "negotiation.compare":
            budget = integer(p["budget_minor"], "budget")
            currency = self._currency(p["currency"])
            offers = []
            for offer in items(p["offers"], "offers"):
                obj(offer, "offer")
                require(set(offer) == {"service", "amount_minor", "currency"}, "invalid offer fields")
                service = string(offer["service"], "service")
                amount = integer(offer["amount_minor"], "amount", 1)
                if self._currency(offer["currency"]) == currency and amount <= budget:
                    offers.append({"service": service, "amount_minor": amount, "currency": currency})
            return {"offers": sorted(offers, key=lambda o: (o["amount_minor"], o["service"]))}
        if op.startswith("preference."):
            key = string(p["key"], "key")
            if op.endswith(".set"):
                self._put(u, "preference", key, {"value": string(p["value"], "value", 4096)})
            return {"key": key, "stored": True} if op.endswith(".set") else {"key": key, "record": self._get(u, "preference", key)}
        if op == "outcome.verify":
            t = self._need(u, "transaction", p["transaction"])
            return {"transaction": t["id"], "verified": t["state"] == "COMPLETED" and bool(t.get("receipt")),
                    "evidence": "local simulation only"}
        if op.startswith("subscription."):
            key = string(p["subscription"], "subscription")
            if op.endswith(".track"):
                require(self._get(u, "subscription", key) is None, "subscription exists")
                s = {"id": key, "renewal_at": integer(p["renewal_at"], "renewal", now + 1),
                     "amount_minor": integer(p["amount_minor"], "amount"), "currency": self._currency(p["currency"]),
                     "state": "TRACKED"}
            else:
                s = self._need(u, "subscription", key)
                require(s["state"] == "TRACKED", "not active")
                s["state"] = "CANCELLED_LOCAL"
            self._put(u, "subscription", key, s)
            return s
        if op.startswith("collaboration."):
            if op.endswith(".assign"):
                self._need(u, "journey", p["journey"])
                task = {"id": self._id(), "journey": p["journey"], "task": string(p["task"], "task"),
                        "participant": string(p["participant"], "participant"), "state": "ASSIGNED_LOCAL"}
            else:
                task = self._need(u, "task", p["task"])
                require(task["state"] == "ASSIGNED_LOCAL", "already finished")
                task["state"] = "FINISHED"
            self._put(u, "task", task["id"], task)
            return task
        if op == "feedback.record":
            self._need(u, "journey", p["journey"])
            f = {"journey": p["journey"], "rating": integer(p["rating"], "rating", 1, 5),
                 "comment": string(p["comment"], "comment", 4096)}
            key = self._id()
            self._put(u, "feedback", key, f)
            return {"id": key, **f}
        if op == "safety.check":
            return {"allowed": self._allowed(u, p["service"], string(p["action"], "action")),
                    "simulation_only": True}
        if op == "observability.summary":
            rows = self.db.execute("SELECT operation,COUNT(*) FROM events WHERE owner=? GROUP BY operation", (u,))
            return {"counts": dict(rows)}
        if op.startswith("memory."):
            key = string(p["key"], "key")
            if op.endswith(".put"):
                self._put(u, "memory", key, {"value": string(p["value"], "value", 4096),
                                               "expires_at": integer(p["expires_at"], "expiry", now + 1, now + 31_536_000)})
            elif op.endswith(".delete"):
                self._delete(u, "memory", key)
            m = self._get(u, "memory", key)
            if m and m["expires_at"] <= now:
                self._delete(u, "memory", key)
                m = None
            return {"key": key, "stored": m is not None} if not op.endswith(".get") else {"key": key, "record": m}
        if op == "recovery.review":
            t = self._need(u, "transaction", p["transaction"])
            return {"transaction": t["id"], "state": t["state"], "recommendation":
                    {"PROPOSED": "review_or_cancel", "APPROVED": "reconcile_receipt_or_cancel",
                     "COMPLETED": "review_receipt", "CANCELLED": "no_action"}[t["state"]]}
        if op == "improvement.propose":
            baseline = integer(p["baseline"], "baseline", 0, 100)
            candidate = integer(p["candidate"], "candidate", 0, 100)
            proposal = {"id": self._id(), "description": string(p["description"], "description", 4096),
                        "baseline": baseline, "candidate": candidate, "state": "PENDING_REVIEW"}
            self._put(u, "improvement", proposal["id"], proposal)
            return proposal
        if op == "improvement.review":
            proposal = self._need(u, "improvement", p["proposal"])
            require(proposal["state"] == "PENDING_REVIEW", "already reviewed")
            accept = boolean(p["accept"], "accept")
            require(not accept or proposal["candidate"] > proposal["baseline"], "no measured improvement")
            proposal["state"] = "APPROVED_FOR_MANUAL_REVIEW" if accept else "REJECTED"
            self._put(u, "improvement", proposal["id"], proposal)
            return proposal
        raise ProtocolError("unknown operation")

    @staticmethod
    def _currency(value):
        require(isinstance(value, str) and len(value) == 3 and value.isascii() and value.isupper() and value.isalpha(),
                "invalid currency")
        return value

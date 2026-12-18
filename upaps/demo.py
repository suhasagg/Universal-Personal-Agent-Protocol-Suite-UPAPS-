"""Twenty synthetic consumer journeys; never contacts a provider."""
import argparse
import json
import uuid
from .engine import Engine, Principal

SCENARIOS = {
    "shopping": ("catalog", "delivery"),
    "travel": ("flight", "hotel"),
    "healthcare": ("appointment", "reminder"),
    "insurance": ("claim-document-review", "status"),
    "banking": ("document-checklist", "support"),
    "recruitment": ("role-review", "interview"),
    "education": ("course", "enrollment"),
    "real-estate": ("listing", "visit"),
    "restaurant": ("menu", "reservation"),
    "entertainment": ("event", "tickets"),
    "subscription": ("renewal-review", "support"),
    "government": ("application-checklist", "appointment"),
    "home-maintenance": ("assessment", "service"),
    "vehicle": ("inspection", "service"),
    "events": ("venue", "catering"),
    "logistics": ("pickup", "tracking"),
    "telecommunications": ("plan", "support"),
    "productivity": ("calendar", "reminder"),
    "customer-support": ("case", "resolution"),
    "family": ("activity", "transport"),
}

class LocalClient:
    def __init__(self, engine, principal):
        self.engine = engine
        self.principal = principal
    def call(self, operation, payload, request_id=None):
        return self.engine.execute(self.principal, {"version": "0.1", "id": request_id or uuid.uuid4().hex,
                                                   "operation": operation, "payload": payload})["result"]

def run(name):
    steps = SCENARIOS[name]
    engine = Engine()
    agent = LocalClient(engine, Principal("demo"))
    human = LocalClient(engine, Principal("demo", "human"))
    try:
        journey = agent.call("journey.plan", {"goal": name, "budget_minor": 10000, "currency": "INR", "steps": list(steps)})
        outcomes = []
        # Synthetic operator approvals, not real user consent. Never use this pattern for live services.
        for index, step in enumerate(steps):
            service = "fixture:" + step
            human.call("trust.register", {"service": service, "verified": True})
            human.call("consent.grant", {"service": service, "action": "purchase", "expires_at": int(engine.clock()) + 60})
            tx = agent.call("transaction.propose", {"journey": journey["id"], "service": service, "amount_minor": 1000})
            human.call("transaction.approve", {"transaction": tx["id"]})
            human.call("transaction.complete", {"transaction": tx["id"], "receipt": f"fixture-{index}"})
            outcomes.append(agent.call("outcome.verify", {"transaction": tx["id"]}))
        human.call("feedback.record", {"journey": journey["id"], "rating": 5, "comment": "Synthetic demonstration"})
        return {"scenario": name, "simulation": True, "outcomes": outcomes,
                "metrics": agent.call("observability.summary", {})}
    finally:
        engine.close()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=[*SCENARIOS, "all"])
    args = parser.parse_args()
    print(json.dumps([run(n) for n in SCENARIOS] if args.scenario == "all" else run(args.scenario), indent=2))

if __name__ == "__main__":
    main()

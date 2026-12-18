"""Explicit local instrumentation. No model, identity, or request payload is exported."""
from __future__ import annotations
import time
import uuid
from .engine import Engine, Principal, ProtocolError, FIELDS
from .telemetry import TelemetryStore

def execute_observed(engine: Engine, principal: Principal, request: dict,
                     store: TelemetryStore) -> dict:
    """Observe an operator-test attempt, separately from workflow commit semantics.

    Metrics are best effort; a telemetry failure must not change a committed local
    action result. The event is an attempt count, not a unique transaction count.
    """
    start=time.monotonic()
    operation=request.get("operation") if isinstance(request,dict) else None
    if not isinstance(operation,str) or operation not in FIELDS:
        return engine.execute(principal,request)
    outcome="failed"
    try:
        result=engine.execute(principal,request)
        outcome="success"
        return result
    except ProtocolError:
        outcome="rejected"
        raise
    finally:
        try:
            store.enqueue({"id":uuid.uuid4().hex,"operation":operation,"outcome":outcome,
                           "mode":"operator-test","duration_ms":min(300000,int((time.monotonic()-start)*1000))})
        except Exception:
            # Observability is not part of the workflow transaction; no automatic retry.
            pass

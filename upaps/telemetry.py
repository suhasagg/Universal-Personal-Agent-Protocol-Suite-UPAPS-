"""Durable, typed aggregate telemetry queue; SQLite for local tests, PostgreSQL for workers."""
from __future__ import annotations
import contextlib
import json
import sqlite3
import uuid
import time
from collections import defaultdict
from .engine import FIELDS

OPS = frozenset(FIELDS) | {"integration." + x for x in ("muse", "poppy", "mcp", "a2a", "ap2")}
OUTCOMES = frozenset(("success", "rejected", "failed"))
MODES = frozenset(("fixture", "operator-test"))
SCHEMA = (
    """CREATE TABLE IF NOT EXISTS telemetry_events (
       id TEXT PRIMARY KEY, operation TEXT NOT NULL, outcome TEXT NOT NULL,
       mode TEXT NOT NULL, duration_ms INTEGER NOT NULL,
       processed INTEGER NOT NULL DEFAULT 0)""",
    """CREATE INDEX IF NOT EXISTS telemetry_pending ON telemetry_events(processed,id)""",
    """CREATE TABLE IF NOT EXISTS telemetry_metrics (
       operation TEXT NOT NULL, outcome TEXT NOT NULL, mode TEXT NOT NULL,
       event_count BIGINT NOT NULL, total_ms BIGINT NOT NULL,
       PRIMARY KEY(operation,outcome,mode))""",
)

def validate_event(event):
    if not isinstance(event, dict) or set(event) != {"id","operation","outcome","mode","duration_ms"}:
        raise ValueError("invalid event shape")
    if not isinstance(event["id"], str) or not 1 <= len(event["id"]) <= 128:
        raise ValueError("invalid event id")
    for field, allowed in (("operation",OPS),("outcome",OUTCOMES),("mode",MODES)):
        if not isinstance(event[field],str) or event[field] not in allowed:
            raise ValueError("invalid " + field)
    if type(event["duration_ms"]) is not int or not 0 <= event["duration_ms"] <= 300000:
        raise ValueError("invalid duration")
    return tuple(event[k] for k in ("id","operation","outcome","mode","duration_ms"))

class TelemetryStore:
    """Each instance owns one connection; use one per worker/request."""
    def __init__(self, dsn: str):
        self.postgres = dsn.startswith(("postgres://", "postgresql://"))
        if self.postgres:
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("Install the postgres extra before using PostgreSQL") from None
            self.db = psycopg.connect(dsn, autocommit=True, connect_timeout=5)
        else:
            if not dsn.startswith("sqlite:///"):
                raise ValueError("configured PostgreSQL or sqlite:/// DSN required")
            self.db = sqlite3.connect(dsn[len("sqlite:///"):], isolation_level=None, timeout=5)
            self.db.execute("PRAGMA busy_timeout=5000")
            self.db.execute("PRAGMA journal_mode=WAL")

    def close(self):
        self.db.close()
    def __enter__(self):
        return self
    def __exit__(self,*args):
        self.close()

    def sql(self, statement, args=()):
        if self.postgres:
            statement=statement.replace("?","%s")
        return self.db.execute(statement,args)

    @contextlib.contextmanager
    def tx(self):
        if self.postgres:
            with self.db.transaction():
                yield
        else:
            self.db.execute("BEGIN IMMEDIATE")
            try:
                yield
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def initialize(self):
        with self.tx():
            # Serialize first-time migrations across Postgres replicas.
            if self.postgres:
                self.sql("SELECT pg_advisory_xact_lock(73190211)")
            for statement in SCHEMA:
                self.sql(statement)

    def enqueue(self, event):
        data = validate_event(event)
        with self.tx():
            cursor = self.sql("""INSERT INTO telemetry_events(id,operation,outcome,mode,duration_ms)
                                 VALUES(?,?,?,?,?) ON CONFLICT(id) DO NOTHING""",data)
            if cursor.rowcount:
                return "accepted"
            old = self.sql("SELECT id,operation,outcome,mode,duration_ms FROM telemetry_events WHERE id=?", (data[0],)).fetchone()
            if tuple(old) != data:
                raise ValueError("event id conflict")
            return "duplicate"

    def drain(self, limit=100):
        if type(limit) is not int or not 1 <= limit <= 500:
            raise ValueError("invalid batch size")
        with self.tx():
            suffix = " FOR UPDATE SKIP LOCKED" if self.postgres else ""
            rows = self.sql("""SELECT id,operation,outcome,mode,duration_ms
                               FROM telemetry_events WHERE processed=0 ORDER BY id LIMIT ?""" + suffix,
                            (limit,)).fetchall()
            groups = defaultdict(lambda: [0,0])
            for id_, operation, outcome, mode, duration in rows:
                group = groups[(operation,outcome,mode)]
                group[0]+=1
                group[1]+=duration
            # deterministic ordering reduces contention among PG workers.
            for key, (count, total) in sorted(groups.items()):
                self.sql("""INSERT INTO telemetry_metrics(operation,outcome,mode,event_count,total_ms)
                    VALUES(?,?,?,?,?) ON CONFLICT(operation,outcome,mode) DO UPDATE SET
                    event_count=telemetry_metrics.event_count + excluded.event_count,
                    total_ms=telemetry_metrics.total_ms + excluded.total_ms""", (*key,count,total))
            for row in rows:
                self.sql("UPDATE telemetry_events SET processed=1 WHERE id=?", (row[0],))
            return len(rows)

    def summary(self):
        rows = self.sql("""SELECT operation,outcome,mode,event_count,total_ms
                             FROM telemetry_metrics ORDER BY event_count DESC,operation,outcome,mode""").fetchall()
        pending = self.sql("SELECT COUNT(*) FROM telemetry_events WHERE processed=0").fetchone()[0]
        return {"groups":[{"operation":op,"outcome":out,"mode":mode,"count":n,
                           "average_ms": round(total/n,2)} for op,out,mode,n,total in rows],
                "processed":sum(r[3] for r in rows),"pending":pending,
                "notice":"Aggregate reference telemetry; does not represent live transactions."}

def seed_fixtures(store):
    """Persist only synthetic aggregate events; stable IDs deduplicate repeated seeds."""
    from .demo import SCENARIOS, run
    for name in SCENARIOS:
        result = run(name)
        for operation, count in result["metrics"]["counts"].items():
            for index in range(count):
                event={"id":str(uuid.uuid5(uuid.NAMESPACE_URL, f"upaps-fixture-v1:{name}:{operation}:{index}")),
                       "operation":operation,"outcome":"success","mode":"fixture",
                       "duration_ms":0}
                store.enqueue(event)

def main():
    import argparse
    import os
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["init","seed","drain","worker"])
    args=parser.parse_args()
    dsn=os.environ.get("UPAPS_TELEMETRY_DSN","sqlite:///telemetry.db")
    with TelemetryStore(dsn) as store:
        store.initialize()
        if args.command=="seed":
            seed_fixtures(store)
        elif args.command=="drain":
            while store.drain():
                pass
            print(json.dumps(store.summary(),indent=2))
        elif args.command=="worker":
            while True:
                if not store.drain():
                    time.sleep(0.5)

if __name__=="__main__":
    main()

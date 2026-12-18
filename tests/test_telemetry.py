import concurrent.futures
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
import uuid
from http.server import ThreadingHTTPServer

from upaps.telemetry import TelemetryStore, seed_fixtures
from upaps.dashboard import make_handler
from upaps.demo import SCENARIOS

def event(id_="e1"):
    return {"id":id_,"operation":"journey.plan","outcome":"success","mode":"fixture","duration_ms":10}

class TelemetryTests(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.dsn="sqlite:///"+str(Path(self.dir.name)/"events.db")
        self.store=TelemetryStore(self.dsn)
        self.store.initialize()
    def tearDown(self):
        self.store.close()
        self.dir.cleanup()
    def test_deduplication_and_conflict(self):
        self.assertEqual(self.store.enqueue(event()),"accepted")
        self.assertEqual(self.store.enqueue(event()),"duplicate")
        with self.assertRaises(ValueError):
            self.store.enqueue({**event(),"duration_ms":11})
        self.assertEqual(self.store.summary()["pending"],1)
        self.assertEqual(self.store.drain(),1)
        self.assertEqual(self.store.drain(),0)
        self.assertEqual(self.store.summary()["processed"],1)
        self.assertEqual(self.store.enqueue(event()),"duplicate")
    def test_rejects_payload_and_invalid_operation(self):
        for payload in ({**event(),"user":"private"},{**event(),"operation":"unknown"},
                        {**event(),"duration_ms":True},{**event(),"mode":"live-payment"}):
            with self.subTest(payload=payload),self.assertRaises(ValueError):
                self.store.enqueue(payload)
    def test_workers_no_double_count(self):
        for i in range(250):
            self.store.enqueue(event(str(i)))
        def worker():
            with TelemetryStore(self.dsn) as store:
                count=0
                while n:=store.drain(13):
                    count+=n
                return count
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(sum(pool.map(lambda _:worker(),range(4))),250)
        summary=self.store.summary()
        self.assertEqual(summary["processed"],250)
        self.assertEqual(summary["pending"],0)
        self.assertEqual(summary["groups"][0]["average_ms"],10)
    def test_seed_and_replay(self):
        seed_fixtures(self.store)
        expected=self.store.summary()["pending"]
        self.assertGreaterEqual(expected,len(SCENARIOS))
        seed_fixtures(self.store)
        self.assertEqual(self.store.summary()["pending"],expected)
        while self.store.drain(30):
            pass
        self.assertEqual(self.store.summary()["processed"],expected)
    def test_dashboard_end_to_end(self):
        read="r"*32
        ingest="i"*32
        with ThreadingHTTPServer(("127.0.0.1",0),make_handler(self.dsn,read,ingest)) as srv:
            thread=threading.Thread(target=srv.serve_forever,daemon=True)
            thread.start()
            root="http://127.0.0.1:"+str(srv.server_address[1])
            def request(path, token=None, data=None):
                headers={} if token is None else {"Authorization":"Bearer "+token}
                if data:
                    headers["Content-Type"]="application/json"
                req=urllib.request.Request(root+path,headers=headers,
                    data=None if data is None else json.dumps(data).encode())
                try:
                    with urllib.request.urlopen(req,timeout=3) as response:
                        return response.status,response.read(),response.headers
                except urllib.error.HTTPError as e:
                    return e.code,e.read(),e.headers
            try:
                status,body,headers=request("/")
                self.assertEqual(status,200)
                self.assertIn(b"Journey intelligence",body)
                self.assertIn("Content-Security-Policy",headers)
                self.assertEqual(request("/dashboard.js")[0],200)
                self.assertEqual(request("/api/metrics")[0],401)
                self.assertEqual(request("/api/metrics",ingest)[0],401)
                self.assertEqual(request("/api/events",read,event())[0],401)
                self.assertEqual(request("/api/events",ingest,event())[0],202)
                self.assertEqual(request("/api/events",ingest,event())[0],200)
                self.store.drain()
                status,body,_=request("/api/metrics",read)
                self.assertEqual(status,200)
                self.assertEqual(json.loads(body)["processed"],1)
                self.assertEqual(request("/api/events",ingest,{**event(),"private":"x"})[0],400)
                self.assertEqual(request("/health")[0],200)
            finally:
                srv.shutdown()
                thread.join(3)

@unittest.skipUnless(os.getenv("UPAPS_TEST_POSTGRES_DSN"),"dedicated PostgreSQL test instance not configured")
class PostgresContractTest(unittest.TestCase):
    def test_postgres_queue(self):
        dsn=os.environ["UPAPS_TEST_POSTGRES_DSN"]
        with TelemetryStore(dsn) as store:
            store.initialize()
            id_=str(uuid.uuid4())
            self.assertEqual(store.enqueue(event(id_)),"accepted")
            self.assertEqual(store.enqueue(event(id_)),"duplicate")
            while store.drain():
                pass
            self.assertEqual(store.sql("SELECT processed FROM telemetry_events WHERE id=?",(id_,)).fetchone()[0],1)

class InstrumentationTest(unittest.TestCase):
    def test_attempt_metrics_payload_not_exported(self):
        from upaps import Engine, Principal, ProtocolError
        from upaps.instrumentation import execute_observed
        with tempfile.TemporaryDirectory() as d:
            with TelemetryStore("sqlite:///"+str(Path(d)/"db")) as store:
                store.initialize()
                engine=Engine()
                try:
                    request={"version":"0.1","id":"r","operation":"journey.plan",
                             "payload":{"goal":"synthetic private text","budget_minor":100,"currency":"INR","steps":["test"]}}
                    execute_observed(engine,Principal("synthetic-owner"),request,store)
                    with self.assertRaises(ProtocolError):
                        execute_observed(engine,Principal("synthetic-owner"),{**request,"id":"r2","payload":{}},store)
                    store.drain()
                    summary=store.summary()
                    self.assertEqual(summary["processed"],2)
                    self.assertNotIn("synthetic",json.dumps(summary))
                    self.assertEqual({r["outcome"] for r in summary["groups"]},{"success","rejected"})
                finally:
                    engine.close()

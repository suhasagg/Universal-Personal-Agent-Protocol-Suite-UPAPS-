"""Authenticated aggregate dashboard server; no external service actions."""
from __future__ import annotations
import hmac
import json
import os
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from .telemetry import TelemetryStore

WEB = Path(__file__).with_name("web")
MAX_POST = 8192

def make_handler(dsn: str, read_token: str, ingest_token: str):
    if min(len(read_token),len(ingest_token)) < 24 or read_token == ingest_token:
        raise ValueError("distinct read/ingest tokens of at least 24 characters required")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            # Do not log headers, body, or query strings.
            return

        def reply(self, status, data, content_type="application/json"):
            if isinstance(data, dict):
                data=json.dumps(data,separators=(",",":")).encode()
            self.send_response(status)
            self.send_header("Content-Type",content_type)
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Content-Security-Policy","default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; style-src 'self'; script-src 'self'")
            self.end_headers()
            self.wfile.write(data)

        def authorized(self, token):
            actual=self.headers.get("Authorization","")
            return hmac.compare_digest(actual.encode(),("Bearer "+token).encode())

        def do_GET(self):
            if self.path in ("/","/dashboard.js","/dashboard.css"):
                name, kind={"/":("index.html","text/html; charset=utf-8"),
                           "/dashboard.js":("dashboard.js","application/javascript; charset=utf-8"),
                           "/dashboard.css":("dashboard.css","text/css; charset=utf-8")}[self.path]
                self.reply(200,(WEB/name).read_bytes(),kind)
                return
            if self.path == "/health":
                try:
                    with TelemetryStore(dsn) as store:
                        store.sql("SELECT 1").fetchone()
                    self.reply(200,{"status":"ready"})
                except Exception:
                    self.reply(503,{"error":"storage unavailable"})
                return
            if self.path != "/api/metrics":
                self.reply(404,{"error":"not found"})
                return
            if not self.authorized(read_token):
                self.reply(401,{"error":"read authorization required"})
                return
            try:
                with TelemetryStore(dsn) as store:
                    self.reply(200,store.summary())
            except Exception:
                self.reply(503,{"error":"storage unavailable"})

        def do_POST(self):
            if self.path != "/api/events":
                self.reply(404,{"error":"not found"})
                return
            if not self.authorized(ingest_token):
                self.reply(401,{"error":"ingest authorization required"})
                return
            try:
                length=int(self.headers.get("Content-Length","-1"))
                if not 0 < length <= MAX_POST or self.headers.get_content_type() != "application/json":
                    raise ValueError()
                event=json.loads(self.rfile.read(length))
                with TelemetryStore(dsn) as store:
                    result=store.enqueue(event)
                self.reply(202 if result=="accepted" else 200,{"status":result})
            except (ValueError,UnicodeError):
                self.reply(400,{"error":"invalid or conflicting event"})
            except Exception:
                self.reply(503,{"error":"storage unavailable"})
    return Handler

def main():
    dsn=os.environ.get("UPAPS_TELEMETRY_DSN","sqlite:///telemetry.db")
    read=os.environ["UPAPS_DASHBOARD_READ_TOKEN"]
    ingest=os.environ["UPAPS_TELEMETRY_INGEST_TOKEN"]
    with TelemetryStore(dsn) as store:
        store.initialize()
    handler=make_handler(dsn,read,ingest)
    with ThreadingHTTPServer((os.getenv("UPAPS_BIND","127.0.0.1"),int(os.getenv("UPAPS_PORT","8080"))),handler) as server:
        server.serve_forever()

if __name__=="__main__":
    main()

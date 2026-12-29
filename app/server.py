"""Local web server for the dashboard. Standard library only. Listens on this computer only."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import config
from app.finder import pipeline
from app.storage import store
from app.verify import places

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get("PORT", "8000"))


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json; charset=utf-8", headers=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            return body if isinstance(body, dict) else {}
        except (ValueError, TypeError):
            return {}

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            with open(os.path.join(ROOT, "web", "index.html"), "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif path == "/api/state":
            self._json({"leads": store.found_leads(), "run": pipeline.snapshot(),
                        "google": dict(places.state, limit=places.limit(), **places.settings()),
                        "defaults": {"city": config.DEFAULT_CITY, "target": config.DEFAULT_TARGET}})
        elif path == "/api/export.csv":
            self._send(200, store.to_csv(), "text/csv; charset=utf-8",
                       {"Content-Disposition": 'attachment; filename="agency_leads.csv"'})
        else:
            self._send(404, "Not found", "text/plain; charset=utf-8")

    def do_POST(self):
        body = self._body()
        if self.path == "/api/run":
            city = str(body.get("city") or config.DEFAULT_CITY).strip()[:60] or config.DEFAULT_CITY
            try:
                target = max(1, min(config.MAX_TARGET, int(body.get("target", config.DEFAULT_TARGET))))
            except (TypeError, ValueError):
                target = config.DEFAULT_TARGET
            ok, msg = pipeline.start(city, target)
            self._json({"ok": ok, "message": msg})
        elif self.path == "/api/check":
            ok, msg = places.start(None if body.get("all") else set(body.get("domains") or []))
            self._json({"ok": ok, "message": msg})
        elif self.path == "/api/stage":
            domain, stage = body.get("domain"), body.get("stage")
            if stage in ("approved", "rejected") and domain in store.all_records():
                store.set_fields(domain, stage=stage)
                self._json({"ok": True})
            else:
                self._json({"ok": False}, 400)
        elif self.path == "/api/rate":
            domain = body.get("domain")
            if domain not in store.all_records():
                return self._json({"ok": False}, 400)
            values = {}
            if str(body.get("rating")) in "012345" and body.get("rating") is not None:
                values["rating"] = int(body["rating"])
            if "notes" in body:
                values["notes"] = str(body["notes"])[:500]
            if values:
                store.set_fields(domain, **values)
            self._json({"ok": True})
        elif self.path == "/api/clear":
            if pipeline.snapshot()["running"]:
                self._json({"ok": False, "message": "Stop the search before deleting leads."}, 409)
            else:
                n = store.clear()
                self._json({"ok": True, "message": f"Deleted {n} records."})
        elif self.path == "/api/stop":
            pipeline.stop()
            self._json({"ok": True})
        else:
            self._send(404, "Not found", "text/plain; charset=utf-8")

    def log_message(self, *args):
        pass  # keep the terminal quiet; progress shows in the dashboard


if __name__ == "__main__":
    store.all_records()  # fails here, with a clear message, if Supabase is not set up
    places.count_today()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Agency leads: open http://127.0.0.1:{PORT} in your browser. Press Ctrl+C to stop.")
    server.serve_forever()
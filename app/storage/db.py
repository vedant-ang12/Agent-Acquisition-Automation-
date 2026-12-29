"""Small Supabase client (REST, standard library). Settings come from the .env file."""
import json
import os
from urllib import error, request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if os.path.exists(os.path.join(ROOT, ".env")):
    with open(os.path.join(ROOT, ".env"), encoding="utf-8-sig") as f:
        for line in f:
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip().strip("\"'")  # .env wins over old Windows variables


def _call(method, path, body=None, prefer=None):
    url, key = os.environ.get("SUPABASE_URL", ""), os.environ.get("SUPABASE_SECRET_KEY", "")
    if not url or "your-project" in url or key.startswith("paste"):
        raise SystemExit("Fill SUPABASE_URL and SUPABASE_SECRET_KEY in the .env file.")
    headers = {"apikey": key, "Content-Type": "application/json"}
    if key.startswith("eyJ"):  # older service_role keys
        headers["Authorization"] = "Bearer " + key
    if prefer:
        headers["Prefer"] = prefer
    data = None if body is None else json.dumps(body).encode()
    req = request.Request(f"{url.rstrip('/')}/rest/v1/{path}", data=data, headers=headers, method=method)
    try:
        with request.urlopen(req, timeout=30) as r:
            text = r.read()
    except error.HTTPError as exc:  # say that it was Supabase, not Google, and why
        why = exc.read().decode("utf-8", "replace")[:200]
        raise error.HTTPError(exc.url, exc.code, f"from Supabase: {why or exc.reason}", exc.headers, None)
    return json.loads(text) if text else []


def select(table, order, query="select=*"):
    rows = []
    while True:  # Supabase returns at most 1000 rows at a time
        part = _call("GET", f"{table}?{query}&order={order}&limit=1000&offset={len(rows)}")
        rows += part
        if len(part) < 1000:
            return rows


def upsert(table, rows):
    for i in range(0, len(rows), 500):
        _call("POST", table, rows[i:i + 500], "resolution=merge-duplicates,return=minimal")


def insert(table, row):
    _call("POST", table, row, "return=minimal")


def update(table, query, values):
    _call("PATCH", f"{table}?{query}", values, "return=minimal")

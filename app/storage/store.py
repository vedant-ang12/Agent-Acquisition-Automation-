"""Saves checked websites to Supabase. Found, Review and Outside leads are shown. Only Found leads count toward the target."""
import csv
import io
import re
import threading

from urllib.parse import quote

from app.storage import db

SHOWN = ("Found", "Review", "Outside")
COLS = ("domain", "url", "name", "city", "status", "reason", "emails", "phones", "address", "source",
        "flags", "checked_at")
_lock = threading.RLock()
_cache = None


def all_records():
    """Loaded from Supabase once, then kept in step with every write."""
    global _cache
    with _lock:
        if _cache is None:
            _cache = {r["domain"]: r for r in db.select("leads", "created_at,domain")}
        return _cache


def save_lead(rec):
    row = {k: rec[k] for k in COLS}
    row["hidden"] = False
    db.upsert("leads", [row])
    with _lock:
        all_records().setdefault(rec["domain"], {}).update(row)


def set_fields(domain, **values):
    db.update("leads", "domain=eq." + quote(domain), values)
    with _lock:
        all_records()[domain].update(values)


def phone_owners():
    with _lock:
        return {re.sub(r"\D", "", p)[-8:]: d for d, r in all_records().items() for p in r.get("phones") or []}


def found_leads():
    """Shown leads, newest first."""
    with _lock:
        leads = [dict(r) for r in all_records().values() if r.get("status") in SHOWN and not r.get("hidden")]
    return list(reversed(leads))


def clear():
    """Hide leads that have no Google check or decision. Nothing is deleted."""
    with _lock:
        n = sum(1 for l in found_leads() if not l.get("stage"))
        db.update("leads", "stage=is.null", {"hidden": True})
        for r in all_records().values():
            if not r.get("stage"):
                r["hidden"] = True
    return n


def to_csv():
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Agency", "Website", "Location", "Status", "Stage", "Email", "Phone", "Address", "Flags", "Contact found on page", "Checked"])
    for l in found_leads():
        w.writerow([l["name"], l["url"], l.get("city", ""), l["status"], l.get("stage") or "", "; ".join(l["emails"]), "; ".join(l["phones"]),
                    l.get("address", ""), "; ".join(l.get("flags", [])), l.get("source", ""), l.get("checked_at", "")])
    return "\ufeff" + out.getvalue()  # byte-order mark so Excel reads accents correctly
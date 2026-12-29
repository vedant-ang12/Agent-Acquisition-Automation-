"""Permanent memory, kept apart from the leads so that 'Delete all leads' does not make the app forget:
every website, email, phone and agency name already checked, the confirmed partners, and each city's search progress."""
import json
import os
import re
import threading
import time
from urllib.parse import quote

from app.storage import db, store

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA = os.path.join(ROOT, "data")
SEEN_PATH = os.path.join(DATA, "seen.json")
PROGRESS_PATH = os.path.join(DATA, "search_progress.json")
PARTNERS_PATH = os.path.join(DATA, "known_partners.json")
LEADS_PATH = os.path.join(DATA, "leads.json")
RETRY = {"Unreachable", "No contact"}  # these are checked again on a later run
NAME_NOISE = re.compile(
    r"\b(study|abroad|overseas|education|educational|consultants?|consultancy|services?|india|pvt|private|"
    r"ltd|limited|llp|llc|the|and|of|in|group|international|admissions?|counsel+ing|counsel|edu|official|"
    r"website|home|welcome|contact|us|best|top)\b")

_lock = threading.RLock()
_index = None


def _read(path, default):
    if not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write(path, obj):
    os.makedirs(DATA, exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
    for _ in range(10):  # Windows may refuse the swap while another program has the file open
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(0.3)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def site_root(domain):
    """The main website name: bangalore.agency.com and agency.com share the root agency.com."""
    parts = domain.split(".")
    keep = 3 if len(parts) > 2 and len(parts[-1]) == 2 and parts[-2] in ("co", "com", "org", "net", "ac") else 2
    if ".".join(parts[-2:]) in ("wixsite.com", "weebly.com", "business.site", "github.io"):
        keep = 3  # shared hosts: each name in front is a different business
    return ".".join(parts[-keep:])


def phone_key(phone):
    return re.sub(r"\D", "", phone)[-8:]


def norm_name(name):
    """The distinctive part of an agency name, so 'Edwise International' and 'Edwise' match."""
    s = re.sub(r"&", " and ", (name or "").lower())
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = NAME_NOISE.sub(" ", s)
    s = re.sub(r"[^a-z0-9]", "", s)
    return s if len(s) >= 6 else ""


def _empty():
    return {"domains": {}, "roots": {}, "emails": {}, "phones": {}, "names": {}}


def _add(data, domain, status, name="", emails=(), phones=()):
    if not domain:
        return
    data["domains"][domain] = status
    data["roots"].setdefault(site_root(domain), domain)
    for e in emails:
        data["emails"].setdefault(e.lower(), domain)
    for p in phones:
        data["phones"].setdefault(phone_key(p), domain)
    n = norm_name(name)
    if n:
        data["names"].setdefault(n, domain)


def _merge_partners(data):
    parts = _read(PARTNERS_PATH, {})
    for d in parts.get("domains", []):
        _add(data, d, "Partner")
    for e in parts.get("emails", []):
        if "@" in e:
            data["emails"].setdefault(e.lower(), e.split("@", 1)[1])


def _index_data():
    """Built once from everything already in Supabase."""
    global _index
    with _lock:
        if _index is None:
            data = _empty()
            for rec in store.all_records().values():
                _add(data, rec["domain"], rec.get("status") or "", rec.get("name") or "",
                     rec.get("emails") or [], rec.get("phones") or [])
            for row in db.select("partners", "kind,value"):
                if row["kind"] == "domains":
                    _add(data, row["value"], "Partner")
                elif "@" in row["value"]:
                    data["emails"].setdefault(row["value"], row["value"].split("@", 1)[1])
            _index = data
        return _index


def before_download(host):
    """Why this website should not be downloaded again, or None if it is new."""
    d = _index_data()
    status = d["domains"].get(host)
    if status and status not in RETRY:
        return f"already checked ({status})"
    other = d["roots"].get(site_root(host))
    if other and other != host and d["domains"].get(other) not in RETRY:
        return f"same website as {other}"
    return None


def after_download(rec):
    """Why this lead repeats one already known (same email, phone or agency name), or None."""
    d = _index_data()
    me = rec["domain"]
    owner = d["roots"].get(site_root(me))
    if owner and owner != me and d["domains"].get(owner) == "Found":
        return f"same website as {owner}"
    for e in rec.get("emails", []):
        other = d["emails"].get(e.lower())
        if other and other != me and site_root(other) != site_root(me):
            return f"same email as {other}"
    for p in rec.get("phones", []):
        other = d["phones"].get(phone_key(p))
        if other and other != me and site_root(other) != site_root(me):
            return f"same phone number as {other}"
    n = norm_name(rec.get("name", ""))
    other = d["names"].get(n) if n else None
    if other and other != me and site_root(other) != site_root(me):
        return f"same agency name as {other}"
    return None


def remember(rec):
    """Record a checked website, whatever its result, so it is not repeated."""
    with _lock:
        d = _index_data()
        _add(d, rec["domain"], rec.get("status", ""), rec.get("name", ""),
             rec.get("emails", []), rec.get("phones", []))


def get_progress(city):
    rows = db.select("search_progress", "city", "select=*&city=eq." + quote(city.lower()))
    saved = rows[0] if rows else {}
    return {"cycle": saved.get("cycle", 0), "next": saved.get("nxt", 0)}


def set_progress(city, cycle, nxt):
    """Save how far the searches for this city have got. Called after each finished round."""
    db.upsert("search_progress", [{"city": city.lower(), "cycle": cycle, "nxt": nxt,
                                   "saved": time.strftime("%Y-%m-%d %H:%M")}])

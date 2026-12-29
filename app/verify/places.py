"""Google Places check for Found leads. Verified = same website or phone, and the business is operating."""
import json
import os
import threading
import time
from urllib import error, request

from app.storage import db, seen, store
from app.verify import scoring

FIELDS = ",".join("places." + f for f in ("id", "formattedAddress", "nationalPhoneNumber", "displayName", "websiteUri", "internationalPhoneNumber",
                                          "businessStatus", "rating", "userRatingCount", "googleMapsUri"))
state = {"running": False, "message": "Ready.", "used": 0, "month": 0, "month_cost": 0, "avg_s": None, "log": []}
SETTINGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "places_settings.json")
_lock = threading.Lock()
RETRY_WAITS = [5, 20, 60]  # seconds to wait after "Too Many Requests"


class RateLimited(Exception):
    pass


class Refused(Exception):
    """Google rejected the request (wrong key, API or billing off, and so on)."""


def _reason(exc):
    """Google's own explanation from an error reply."""
    body = exc.read().decode("utf-8", "replace")
    try:
        return json.loads(body)["error"]["message"]
    except (ValueError, KeyError, TypeError):
        return body[:200] or str(exc.reason)


def _send(req):
    """Send a Google request. On 429, wait and retry; a daily limit is not retried."""
    for wait in RETRY_WAITS + [None]:
        try:
            with request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except error.HTTPError as exc:
            if 400 <= exc.code < 500 and exc.code != 429:
                raise Refused(f"{exc.code}: {_reason(exc)}")
            if exc.code != 429:
                raise
            why = _reason(exc)
            if wait is None or "per day" in why.lower():
                raise RateLimited(why)
            log(f"Google is rate limiting. Waiting {wait}s.")
            time.sleep(wait)


def limit():
    return int(os.environ.get("GOOGLE_DAILY_LIMIT") or 100)


def settings():
    try:
        with open(SETTINGS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


_totals = {"cost": 0.0, "seconds": 0.0, "timed": 0}


def _today():
    return time.strftime("%Y-%m-%d", time.gmtime())


def _publish():
    state.update(month_cost=round(_totals["cost"], 2),
                 avg_s=round(_totals["seconds"] / _totals["timed"], 2) if _totals["timed"] else None)


def count_today():
    """Read this month's usage, cost and speed from the google_checks table."""
    month = time.strftime("%Y-%m-01T00:00:00Z", time.gmtime())
    rows = db.select("google_checks", "id", f"select=*&at=gte.{month}")
    today = _today()
    secs = [r["seconds"] for r in rows if r.get("seconds")]
    _totals.update(cost=sum(r.get("cost_inr") or 0 for r in rows), seconds=sum(secs), timed=len(secs))
    state.update(day=today, month=len(rows), used=sum(str(r.get("at", today)).startswith(today) for r in rows))
    _publish()


def record(domain, cost, seconds):
    """Save one request and add it to the running totals, without reading the whole month again."""
    db.insert("google_checks", {"domain": domain, "cost_inr": cost, "seconds": seconds})
    state["used"] += 1
    state["month"] += 1
    _totals["cost"] += cost
    if seconds:
        _totals["seconds"] += seconds
        _totals["timed"] += 1
    _publish()


def log(msg):
    state["message"] = msg
    state["log"] = (state["log"] + [f"{time.strftime('%H:%M:%S')}  {msg}"])[-100:]


def lookup(lead):
    body = json.dumps({"textQuery": f"{lead['name']} {lead.get('city', '')}"}).encode()
    req = request.Request("https://places.googleapis.com/v1/places:searchText", data=body, headers={
        "Content-Type": "application/json", "X-Goog-Api-Key": os.environ["GOOGLE_PLACES_KEY"],
        "X-Goog-FieldMask": FIELDS})
    found = _send(req).get("places", [])
    phones = {seen.phone_key(p) for p in lead.get("phones", [])}
    city = (lead.get("city") or "").lower()
    for p in found[:5]:
        url = p.get("websiteUri") or ""
        site = url.split("//")[-1].split("/")[0].lower().removeprefix("www.")
        theirs = {seen.phone_key(p.get(k, "")) for k in ("nationalPhoneNumber", "internationalPhoneNumber")} - {""}
        web = seen.site_root(site) == seen.site_root(lead["domain"]) if site else None
        tel = bool(theirs & phones) if theirs and phones else None
        if not (web or tel):
            continue
        status, address = p.get("businessStatus", ""), p.get("formattedAddress", "")
        in_city = city in address.lower() if city and address else None
        checks = [{"check": "google_profile", "passed": status == "OPERATIONAL" if status else None},
                  {"check": "google_website", "passed": web}, {"check": "google_phone", "passed": tel},
                  {"check": "google_address", "passed": in_city}]
        return {"status": "matched by " + ("website" if web else "phone"), "business_status": status,
                "rating": p.get("rating"), "review_count": p.get("userRatingCount"), "address": address,
                "maps_link": p.get("googleMapsUri", ""), "checks": checks}
    return {"status": "no confident match", "checks": []}


def stage_of(result):
    ok = result["status"].startswith("matched") and result.get("business_status") == "OPERATIONAL"
    return "verified" if ok else "needs_review"


def _run(leads):
    try:
        state["log"] = []
        count_today()
        for i, lead in enumerate(leads, 1):
            if state.get("day") != _today():  # a new day or month began during the run
                count_today()
            if state["used"] >= limit():
                log(f"This app's daily limit of {limit()} is reached (GOOGLE_DAILY_LIMIT in .env). "
                    "It resets at 5:30 am India time.")
                return
            log(f"Checking {i} of {len(leads)}: {lead['name']}")
            cfg = settings()
            free = state["month"] < cfg.get("free_requests_per_month", 1000)
            cost = 0 if free else (cfg.get("price_per_1000_inr") or 0) / 1000
            began = time.time()
            billable = True
            try:
                result = lookup(lead)
            except (RateLimited, Refused):
                billable = False  # a refused request is not billed or counted
                raise
            finally:  # a timeout or server error still counts toward the limit
                if billable:
                    record(lead["domain"], cost, round(time.time() - began, 2))
            stage = "approved" if lead.get("stage") == "approved" else stage_of(result)  # keep your approval
            store.set_fields(lead["domain"], stage=stage, google=result,
                             score=scoring.score_of(result["checks"]))
            log(f"{lead['name']}: {result['status']}")
        log(f"Done: {len(leads)} checked.")
    except RateLimited as exc:
        log(f"Stopped by Google's limit: {str(exc)[:250]}")
    except Refused as exc:
        log(f"Google refused the request. {str(exc)[:300]}")
    except Exception as exc:
        log(f"Stopped: {str(exc)[:300]}")
    finally:
        state["running"] = False


def start(domains):
    if os.environ.get("GOOGLE_PLACES_KEY", "paste").startswith("paste"):
        return False, "Add GOOGLE_PLACES_KEY to the .env file and restart."
    with _lock:
        if state["running"]:
            return False, "A check is already running."
        leads = [l for l in store.found_leads()
                 if (domains is None or l["domain"] in domains) and l["status"] == "Found" and not l.get("google") and l.get("stage") != "rejected"]
        if not leads:
            return False, "Nothing new to check."
        state["running"] = True
    threading.Thread(target=_run, args=(leads,), daemon=True).start()
    return True, "Started."
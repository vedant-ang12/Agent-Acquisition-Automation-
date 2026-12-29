"""Finds agencies for one city until the target number of leads is reached.
Searches run in rounds, the websites from each round are read four at a time, and every step is timed.
Progress is kept per city, so the next run continues where the last one stopped."""
import csv
import os
import platform
import re
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

from app import config
from app.finder import classify, scrape, search
from app.storage import seen, store

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SKIP_FILE = os.path.join(ROOT, "data", "skip_domains.txt")
SPEED_DIR = os.path.join(ROOT, "data", "speed")
SPEED_CSV = os.path.join(SPEED_DIR, "speed_runs.csv")
SPEED_COLS = ["date", "time", "run_id", "machine", "city", "target", "found", "run_seconds",
              "seconds_per_lead", "search_s", "download_s", "rules_s", "result"]
READY = "Ready. Choose a city and press Find leads."

_lock = threading.Lock()
_state = {
    "running": False, "stop": False, "started": None, "found": 0, "target": 0,
    "message": READY, "log": deque(maxlen=300), "steps": [], "last": None,
}


def _log(msg):
    with _lock:
        _state["log"].append(f"{time.strftime('%H:%M:%S')}  {msg}")
        _state["message"] = msg


def _step(who, site, seconds):
    with _lock:
        _state["steps"].append({"who": who, "site": site, "seconds": round(seconds, 2)})
        del _state["steps"][:-500]


def _totals_and_averages(steps):
    sums, counts = {}, {}
    for s in steps:
        sums[s["who"]] = sums.get(s["who"], 0) + s["seconds"]
        counts[s["who"]] = counts.get(s["who"], 0) + 1
    totals = {k: round(v, 1) for k, v in sums.items()}
    averages = {k: round(sums[k] / counts[k], 2) for k in sums}
    return totals, averages


def snapshot():
    with _lock:
        if _state["running"]:
            elapsed = round(time.time() - _state["started"], 1)
            found, target = _state["found"], _state["target"]
        else:
            last = _state["last"] or {}
            elapsed, found, target = last.get("run_seconds", 0), last.get("found", 0), last.get("target", 0)
        totals, averages = _totals_and_averages(_state["steps"])
        return {
            "running": _state["running"], "message": _state["message"], "log": list(_state["log"]),
            "elapsed_s": elapsed,
            "progress": {"found": found, "target": target},
            "speed": {
                "elapsed_s": elapsed,
                "per_lead_s": round(elapsed / found, 1) if found else None,
                "averages": averages, "totals": totals,
                "steps": list(reversed(_state["steps"][-12:])),
            },
        }


def stop():
    _state["stop"] = True
    _log("Stopping after the current website.")


def _skip_list():
    if not os.path.exists(SKIP_FILE):
        return set()
    with open(SKIP_FILE, encoding="utf-8") as f:
        return {line.strip().lower().removeprefix("https://").removeprefix("www.").rstrip("/")
                for line in f if line.strip() and not line.startswith("#")}


def start(city, target):
    city = config.CITY_ALIASES.get(city.lower(), city)
    city = next((c for c in config.NEARBY_AREAS if c.lower() == city.lower()), city)  # "goa" -> "Goa"
    with _lock:
        if _state["running"]:
            return False, "A run is already going."
        _state.update(running=True, stop=False, started=time.time(), found=0, target=target, steps=[])
        _state["log"].clear()
    threading.Thread(target=_run, args=(city, target), daemon=True).start()
    return True, "Started."


def _read_site(host, city, owners):
    start = f"https://{host}"
    t = time.time()
    pages = scrape.crawl(start)
    download = time.time() - t

    # No email in the plain HTML, or no plain HTML at all: open the page in a browser so JavaScript runs.
    needs_browser = config.RENDER_JS and (not pages or not classify.build(host, pages)["emails"])
    if needs_browser:
        t = time.time()
        rendered = scrape.render_pages([url for url, _ in pages] or [start])
        download += time.time() - t
        if rendered:
            pages = rendered

    t = time.time()
    rec = classify.build(host, pages, city, owners) if pages else classify.unreachable(host)
    return host, rec, download, time.time() - t
def _read_site_safe(host, city, owners):
    """Like _read_site, but one bad website cannot stop the whole run. It is saved as Unreachable."""
    try:
        return _read_site(host, city, owners)
    except Exception as exc:
        _log(f"{host}: could not be read ({str(exc)[:80]}). Marked Unreachable; the run continues.")
        return host, classify.unreachable(host), 0.0, 0.0

def _contact_text(rec):
    return ", ".join(rec["emails"][:1] + rec["phones"][:1]) or "no contact"


def _save(rec):
    """Save one result. A save that still fails is logged and the run carries on."""
    try:
        store.save_lead(rec)
    except OSError as exc:
        _log(f"Could not save {rec['domain']} ({exc}). It will be checked again next run.")


def _search_and_read(city, target):
    prog = seen.get_progress(city)
    cycle, start = prog["cycle"], prog["next"]
    queries = search.query_plan(city, cycle)
    if start >= len(queries):  # this city's searches are used up: start the next cycle with new wordings
        cycle += 1
        start = 0
        queries = search.query_plan(city, cycle)
        _log(f"All searches for {city} have been used. Starting cycle {cycle + 1} with new wordings.")
    skipfile = _skip_list()
    owners = store.phone_owners()  # which website each number was first found on
    tried, found = set(), 0
    rounds = [(off, queries[off:off + config.QUERIES_PER_CHUNK])
              for off in range(start, len(queries), config.QUERIES_PER_CHUNK)]
    _log(f"Continuing {city} from search {start + 1} of {len(queries)}. Target: {target} leads.")

    for number, (offset, chunk) in enumerate(rounds, 1):
        if _state["stop"]:
            _log("Stopped by you.")
            return "Stopped"

        for wait in config.SEARCH_RETRY_WAITS + [None]:
            t = time.time()
            try:
                hosts = search.run_queries(chunk, tried, _log)
                _step("Web search", "", time.time() - t)
                break
            except RuntimeError as exc:
                _step("Web search", "", time.time() - t)
                _log(str(exc))
                if wait is None:
                    return "Search failed"
                _log(f"Waiting {wait}s, then trying again.")
                until = time.time() + wait
                while time.time() < until and not _state["stop"]:
                    time.sleep(1)
                if _state["stop"]:
                    _log("Stopped by you.")
                    return "Stopped"
        tried.update(hosts)

        todo = []
        for h in hosts:
            why = "in the skip list" if h in skipfile else seen.before_download(h)
            if why:
                _log(f"Skipped {h}: {why}")
            else:
                todo.append(h)
        _log(f"Search round {number} of {len(rounds)}: {len(todo)} new websites to read.")

        for i in range(0, len(todo), config.READ_WORKERS):
            if _state["stop"]:
                _log("Stopped by you.")
                return "Stopped"
            batch = todo[i:i + config.READ_WORKERS]
            with ThreadPoolExecutor(max_workers=config.READ_WORKERS) as pool:
                results = list(pool.map(lambda h: _read_site_safe(h, city, owners), batch))
            for host, rec, download, rules in results:
                _step("Download pages", host, download)
                _step("Rules check", host, rules)
                for p in rec["phones"]:
                    owners.setdefault(re.sub(r"\D", "", p)[-8:], host)
                why = seen.after_download(rec) if rec["status"] == "Found" else None
                if why:  # the same agency under another website: not a new lead
                    rec.update(status="Duplicate", reason=why)
                seen.remember(rec)
                _save(rec)
                if rec["status"] == "Found":
                    found += 1
                    with _lock:
                        _state["found"] = found
                    _log(f"Lead {found} of {target}: {rec['name']} | {host} | {_contact_text(rec)}")
                    if found >= target:
                        _log(f"Target reached: {target} leads.")
                        return "Target reached"
                else:
                    _log(f"Skipped {host}: {rec['reason']}")
        seen.set_progress(city, cycle, offset + len(chunk))  # saved only when the whole round is done

    _log(f"All searches in this cycle used. Found {found} of {target} leads. "
         f"Run again to continue with new wordings.")
    return "All searches used"


def _save_speed(summary):
    os.makedirs(SPEED_DIR, exist_ok=True)
    is_new = not os.path.exists(SPEED_CSV)
    with open(SPEED_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SPEED_COLS)
        if is_new:
            w.writeheader()
        w.writerow(summary)


def _finish(city, target, result, started, run_id):
    elapsed = round(time.time() - started, 1)
    with _lock:
        found = _state["found"]
        totals, _ = _totals_and_averages(_state["steps"])
        _state["running"] = False
    summary = {
        "date": time.strftime("%Y-%m-%d"), "time": time.strftime("%H:%M:%S"), "run_id": run_id,
        "machine": platform.node(), "city": city, "target": target, "found": found,
        "run_seconds": elapsed, "seconds_per_lead": round(elapsed / found, 1) if found else "",
        "search_s": totals.get("Web search", 0), "download_s": totals.get("Download pages", 0),
        "rules_s": totals.get("Rules check", 0), "result": result,
    }
    with _lock:
        _state["last"] = summary
    try:
        _save_speed(summary)
    except OSError as exc:
        _log(f"Could not save the speed report: {exc}")
    _log(f"Finished: {result}. Time taken: {elapsed}s.")


def _run(city, target):
    started, run_id, result = time.time(), time.strftime("%Y%m%d-%H%M%S"), "Error"
    try:
        result = _search_and_read(city, target)
    except Exception as exc:  # a bug must not leave the app stuck on Running
        _log(f"Run stopped by an error: {exc}")
    finally:
        _finish(city, target, result, started, run_id)
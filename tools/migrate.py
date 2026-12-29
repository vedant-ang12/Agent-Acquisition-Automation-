"""One-time copy of the old data files into Supabase. Old files are only read."""
import json
import os
import sqlite3

from app.storage import db, seen, store
from app.verify import places, scoring


def main():
    leads = seen._read(seen.LEADS_PATH, {})
    memory = seen._read(os.path.join(seen.DATA, "seen.json"), {}).get("domains", {})
    rows = []
    for d in set(leads) | set(memory):
        rec = leads.get(d)
        row = {k: (rec or {}).get(k, [] if k in ("emails", "phones", "flags") else "") for k in store.COLS}
        row.update(domain=d, hidden=rec is None)
        if rec is None:
            row.update(status=memory[d], name="", url=f"https://{d}")
        rows.append(row)
    db.upsert("leads", rows)
    parts = seen._read(seen.PARTNERS_PATH, {})
    db.upsert("partners", [{"kind": k, "value": v.lower()} for k in ("domains", "emails") for v in set(parts.get(k, []))])
    db.upsert("search_progress", [{"city": c, "cycle": p.get("cycle", 0), "nxt": p.get("next", 0),
                                   "saved": p.get("saved", "")}
                                  for c, p in seen._read(os.path.join(seen.DATA, "search_progress.json"), {}).items()])
    print(f"Old files: {len(leads)} leads, {len(rows)} websites. Supabase now has {len(db.select('leads', 'domain', 'select=domain'))}.")


def review():
    """Bring ratings, notes, Google checks and usage from Agency Review (data/review.db)."""
    path = os.path.join(seen.DATA, "review.db")
    if not os.path.exists(path):
        return print("No data/review.db, so no old reviews to copy.")
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    known = store.all_records()
    checked = 0
    for r in map(dict, conn.execute("select * from leads")):
        if r["domain"] not in known:
            row = {k: r.get(k) or "" for k in store.COLS}
            row.update({k: json.loads(r.get(k) or "[]") for k in ("emails", "phones", "flags")})
            row["url"] = "https://" + r["domain"]
            store.save_lead(row)
        values = {"rating": r.get("rating") or 0, "notes": r.get("notes") or ""}
        if r.get("places_json"):
            result = json.loads(r["places_json"])
            result["checks"] = json.loads(r.get("auth_checks") or "[]")
            values.update(google=result, stage=places.stage_of(result), score=scoring.score_of(result["checks"]))
            checked += 1
        store.set_fields(r["domain"], **values)
    for day, count in conn.execute("select day, count from api_usage").fetchall():
        for _ in range(count):
            db.insert("google_checks", {"at": day + "T12:00:00Z"})
    print(f"Agency Review: copied {checked} Google checks.")


if __name__ == "__main__":
    main()
    review()

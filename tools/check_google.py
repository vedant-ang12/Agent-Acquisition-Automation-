"""Send one test request to Google Places and print the full reply. Run: python -m tools.check_google"""
import json
import os
from urllib import error, request

from app.storage import db  # loads .env

key = os.environ.get("GOOGLE_PLACES_KEY", "")
print(f"Key in use ends with: {key[-4:] or '(none)'}")
req = request.Request(
    "https://places.googleapis.com/v1/places:searchText",
    data=json.dumps({"textQuery": "ScholarshipKart"}).encode(),
    headers={"Content-Type": "application/json", "X-Goog-Api-Key": key,
             "X-Goog-FieldMask": "places.id,places.displayName"},
)
try:
    with request.urlopen(req, timeout=20) as r:
        print("OK", r.status)
        print(r.read().decode("utf-8", "replace")[:500])
except error.HTTPError as exc:
    print("FAILED", exc.code)
    print(exc.read().decode("utf-8", "replace"))

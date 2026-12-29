"""Authenticity score from the Google checks only.
None means no Google evidence, so the lead is not scored."""
WEIGHTS = {"google_profile": 40, "google_website": 25, "google_phone": 20, "google_address": 15}
PENALTY = {"google_profile": 30, "google_website": 15, "google_phone": 15, "google_address": 10}


def score_of(checks):
    judged = [c for c in checks if c.get("passed") is not None]
    if not judged:
        return None
    earned = sum(WEIGHTS.get(c["check"], 0) for c in judged if c["passed"] is True)
    lost = sum(PENALTY.get(c["check"], 0) for c in judged if c["passed"] is False)
    return max(0, min(100, earned - lost))
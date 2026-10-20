"""A pattern-matching baseline that stands in for a model (used in tests and CI).

It finds fields with regular expressions. It reads clean typed forms well and fails on what
real claims contain: dates in words, amounts like "about 45k" or "1.2 lakh", and OCR noise in
policy numbers. Every failure sends the claim to a person, so it is safe, but it saves little time.
"""

from __future__ import annotations

import json
import re

KEYWORDS = [("THEFT", ("stolen", "theft", "missing from")), ("WINDSCREEN", ("windscreen", "glass")),
            ("FIRE", ("fire",)), ("FLOOD", ("flood", "submerged", "water")), ("COLLISION", ("hit", "collid", "scrap", "accident"))]


def extract(text: str) -> dict:
    pn = re.search(r"SA-MTR-\d{7}\b", text)
    reg = re.search(r"\b[A-Z]{2} \d{2} [A-Z]{2} \d{4}\b", text)
    date_m = re.search(r"(?:incident|on)\D{0,4}(\d{2}/\d{2}/\d{4}|\d{4}-\d{2}-\d{2})", text, re.IGNORECASE)
    amt = re.search(r"Rs\.? ?(\d[\d,]*)", text)
    lowered = text.lower()
    loss = next((t for t, words in KEYWORDS if any(w in lowered for w in words)), "COLLISION")
    iso = None
    if date_m:
        d = date_m.group(1)
        iso = d if "-" in d else f"{d[6:]}-{d[3:5]}-{d[:2]}"
    return {"policy_number": pn.group(0) if pn else None, "vehicle_reg": reg.group(0) if reg else None,
            "incident_date": iso, "incident_date_quote": date_m.group(1) if date_m else None,
            "loss_type": loss, "estimated_amount": int(amt.group(1).replace(",", "")) if amt else None,
            "amount_quote": amt.group(0) if amt else None,
            "injuries": None if "injured? yes" in lowered or "hospital" in lowered else False,
            "summary": "Fields found by pattern matching."}


def mock_model(messages: list[dict]) -> str:
    text = messages[-1]["content"].split("Claim text:\n", 1)[1]
    return json.dumps(extract(text))

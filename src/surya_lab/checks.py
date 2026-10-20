"""Everything code can check exactly (Chapter 7): parsing, matching and the routing rules.

The model finds the fields and quotes where it found the date and the amount. Code reads those
quotes itself, matches the policy and registration against the policy record, scans for red-flag
words, and decides the route. Code can always send a claim to a person; it never declines one.
"""

from __future__ import annotations

import re
from datetime import date

from . import data

LOSS_TYPES = ("COLLISION", "THEFT", "FIRE", "FLOOD", "WINDSCREEN")
FAST_TRACK_LOSSES = {"COLLISION", "FIRE", "FLOOD", "WINDSCREEN"}
FAST_TRACK_LIMIT = 50000
ROUTES = ("FAST_TRACK", "ADJUSTER_REVIEW", "REQUEST_INFO")
OCR_DIGITS = str.maketrans({"O": "0", "o": "0", "S": "5", "l": "1", "I": "1", "B": "8", "b": "8"})
RED_FLAGS = re.compile(r"\b(stolen|theft|missing from|hospital|fractur\w*|ambulance|admitted|FIR|police)\b|injured\?\s*yes",
                       re.IGNORECASE)
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def norm_policy(value: str | None) -> str | None:
    if not value:
        return None
    v = re.sub(r"\s+", "", str(value)).upper()
    m = re.fullmatch(r"SA-MTR-([0-9OSLIB]{7})", v)
    return f"SA-MTR-{m.group(1).replace('L', 'l').translate(OCR_DIGITS)}" if m else v


def norm_reg(value: str | None) -> str:
    return re.sub(r"[^A-Z0-9]", "", str(value or "").upper())


def in_text(fragment: str | None, text: str) -> bool:
    """Is the quoted fragment really in the claim text (ignoring spacing, case and OCR digit swaps)?"""
    if not fragment:
        return False
    squash = lambda s: re.sub(r"\s+", " ", s).strip().lower().translate(str.maketrans({"o": "0", "s": "5", "l": "1", "b": "8"}))
    return squash(fragment) in squash(text)


def _lower(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _squash(s: str) -> str:
    """Lower case with OCR digit swaps undone; same length as _lower(s), so positions line up."""
    return _lower(s).translate(str.maketrans({"o": "0", "s": "5", "l": "1", "b": "8"}))


def locate(fragment: str | None, text: str) -> int:
    """Where the quoted fragment starts in the claim text (ignoring spacing, case and OCR swaps), or -1."""
    return _squash(text).find(_squash(fragment)) if fragment else -1


AMOUNT_AT = re.compile(r"(?:about |around |approx\.? )?(?:rs\.? ?|inr ?)?[0-9osbl][0-9osbl.,]*(?: ?(?:lakh|lac|k)\b)?")
DATE_FORMS = re.compile(r"\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{4}|\d{1,2}(?:st|nd|rd|th)? [a-z]+ \d{4}|[a-z]+ \d{1,2},? \d{4}")
NOT_INCIDENT = re.compile(r"report|notic|received|submitted")


def _amount_in(span_start: int, span_end: int, lower: str) -> tuple[int, str] | None:
    """The first money expression inside the quoted span (a quote may include its label)."""
    for m in AMOUNT_AT.finditer(lower, span_start, max(span_end, span_start + 1) + 12):
        if re.search(r"\d|[osbl]{2}", m.group(0)) and re.search(r"rs|inr|lakh|lac|\dk\b|\d k\b", m.group(0)):
            return m.start(), m.group(0)
    return None


def verified_amount(quote: str | None, text: str) -> int | None:
    """Re-read the WHOLE amount at the quoted position, so a truncated quote cannot pass ('Rs. 2,' from 'Rs. 2,06,000')."""
    pos = locate(quote, text)
    if pos < 0:
        return None
    lower = _lower(text)
    found = _amount_in(pos, pos + len(_lower(quote)), lower)
    if not found:
        return None  # a bare number (a date, a registration) is not an amount
    start, expr = found
    if not re.search(r"cost|c0st|estimate|amount|repair|garage", lower[max(0, start - 40):start]):
        return None  # the amount must sit next to words that say it is the estimate
    return parse_amount(expr.rstrip(".,"))


def verified_date(quote: str | None, text: str) -> date | None:
    """Read the date at the quoted position, and refuse it if the words just before the date (inside or before the
    quote) say it is a report or notice date."""
    pos = locate(quote, text)
    if pos < 0:
        return None
    lower = _lower(text)
    m = DATE_FORMS.search(lower, pos, pos + len(_lower(quote)) + 1)
    date_start = m.start() if m else pos
    if NOT_INCIDENT.search(lower[max(0, date_start - 25):date_start]):
        return None
    return parse_date(quote)


def has_incident_date(text: str) -> bool:
    """Does the claim contain any full date (with a year) that is not labelled as a report or notice date?"""
    lower = _lower(text)
    return any(parse_date(m.group(0)) and not NOT_INCIDENT.search(lower[max(0, m.start() - 25):m.start()])
               for m in DATE_FORMS.finditer(lower))


def parse_date(quote: str | None) -> date | None:
    """Read a date from the claimant's own words. A date without a year is not trusted."""
    if not quote:
        return None
    q = quote.strip().lower().replace(",", " ")
    for pattern, order in ((r"(\d{4})-(\d{2})-(\d{2})", "ymd"), (r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", "dmy")):
        m = re.search(pattern, q)
        if m:
            a, b, c = map(int, m.groups())
            try:
                return date(a, b, c) if order == "ymd" else date(c, b, a)
            except ValueError:
                return None
    day = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\b", q)
    month = next((n for k, n in MONTHS.items() if re.search(rf"\b{k}[a-z]*\b", q)), None)
    year = re.search(r"\b(20\d{2})\b", q)
    if day and month and year:
        try:
            return date(int(year.group(1)), month, int(day.group(1)))
        except ValueError:
            return None
    return None


def parse_amount(quote: str | None) -> int | None:
    """Read an amount from the claimant's own words: 'Rs. 1,20,000', 'about 45k', '1.2 lakh', OCR swaps."""
    if not quote:
        return None
    fixed = re.sub(r"[0-9OoSslIBb,.]+", lambda m: m.group(0).translate(OCR_DIGITS).replace("s", "5")
                   if re.search(r"\d", m.group(0)) or re.fullmatch(r"[OoSslIBb][OoSslIBb,]{2,}", m.group(0)) else m.group(0), quote)
    q = fixed.lower().replace("rs.", " ").replace("rs", " ").replace("inr", " ")
    m = re.search(r"(\d+(?:\.\d+)?)\s*(lakh|lac|k)\b", q)
    if m:
        return int(round(float(m.group(1)) * (100000 if m.group(2).startswith("la") else 1000)))
    m = re.search(r"\d[\d,]*", q)
    return int(m.group(0).replace(",", "")) if m else None


def route(fields: dict, text: str) -> tuple[str, list[str]]:
    """Decide the route from the extracted fields and the claim text. Returns (route, reasons).

    Where code can read a value itself from the quoted words (the incident date, the amount), it uses its own
    reading and records it in fields as *_checked; the model's reading is kept for comparison."""
    reasons: list[str] = []
    pn = norm_policy(fields.get("policy_number"))
    policy = data.policies().get(pn) if pn and in_text(fields.get("policy_number"), text) else None
    incident = verified_date(fields.get("incident_date_quote"), text)
    fields["incident_date_checked"] = incident.isoformat() if incident else None
    if policy is None:
        return "REQUEST_INFO", ["policy_not_found_in_claim"]
    if fields.get("incident_date") is None or not has_incident_date(text):
        return "REQUEST_INFO", ["incident_date_missing"]
    if incident is None:
        reasons.append("incident_date_not_verified")
    elif not (date.fromisoformat(policy["start"]) <= incident <= date.fromisoformat(policy["end"])):
        reasons.append("incident_outside_policy_period")
    if norm_reg(fields.get("vehicle_reg")) != norm_reg(policy["vehicle_reg"]) or not in_text(fields.get("vehicle_reg"), text):
        reasons.append("registration_does_not_match_policy")
    if policy["cover"] != "COMPREHENSIVE":
        reasons.append("own_damage_not_covered")
    if fields.get("loss_type") not in FAST_TRACK_LOSSES:
        reasons.append("loss_type_needs_adjuster")
    if fields.get("injuries") is not False:
        reasons.append("injuries_reported_or_unknown")
    amount = verified_amount(fields.get("amount_quote"), text)
    fields["estimated_amount_checked"] = amount
    if amount is None:
        reasons.append("amount_not_verified")
    elif amount > FAST_TRACK_LIMIT or amount > policy["sum_insured"]:
        reasons.append("amount_above_fast_track_limit")
    if RED_FLAGS.search(text):
        reasons.append("red_flag_words_in_claim")
    return ("ADJUSTER_REVIEW" if reasons else "FAST_TRACK"), reasons

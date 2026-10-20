"""Find where the true values appear in a claim, so tests can check the routing rules against the answer key."""

import re
from datetime import date

from surya_lab.checks import verified_date

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
OCR = str.maketrans({"0": "O", "5": "S", "1": "l", "8": "B"})


def ordinal(n):
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def indian(n):
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail, parts = s[:-3], s[-3:], []
    while len(head) > 2:
        parts.insert(0, head[-2:]); head = head[:-2]
    return ",".join(([head] if head else []) + parts + [tail])


def find(cands, text):
    return next((c for c in cands if c and c in text), None)


def oracle_fields(label, text):
    d = date.fromisoformat(label["incident_date"]) if label["incident_date"] else None
    a = label["estimated_amount"]
    date_c = [d.strftime("%d/%m/%Y"), d.isoformat(), f"{ordinal(d.day)} {MONTHS[d.month-1]} {d.year}",
              f"{MONTHS[d.month-1]} {d.day}, {d.year}", d.strftime("%d-%m-%Y")] if d else []
    amt_c = [f"Rs. {indian(a)}", f"Rs. {indian(a)}".translate(OCR), f"about {a / 100000:.1f} lakh".replace(".0 lakh", " lakh"),
             f"about {a // 1000}k", f"around Rs {indian(a)}"]
    pn = label["policy_number"]
    pn_text = find([pn, pn[:7] + pn[7:].translate(OCR)] if pn else [], text)
    return {"policy_number": pn_text, "vehicle_reg": label["vehicle_reg"], "incident_date": label["incident_date"],
            "incident_date_quote": next((c for c in date_c if c in text and verified_date(c, text)), None), "loss_type": label["loss_type"],
            "estimated_amount": a, "amount_quote": find(amt_c, text), "injuries": label["injuries"]}

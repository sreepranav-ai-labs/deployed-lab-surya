"""Phase 1: read a first notice of loss, check it, and route it.

The model does one job: find the fields in whatever the claimant sent and quote where it found
the date and the amount. Code does the rest (Chapter 7):
  - it reads the quoted date and amount itself and checks they match what the model reported
  - it corrects OCR errors in the policy number and matches policy and registration to the record
  - it scans the claim for red-flag words (theft, hospital, police) whatever the model says
  - it decides the route; any doubt goes to an adjuster, and nothing is ever declined or paid here
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from deployed_kit import Gateway, Tracer

from ..checks import LOSS_TYPES, route
from .prompts import SYSTEM, USER

FIELDS = ("policy_number", "vehicle_reg", "incident_date", "incident_date_quote", "loss_type",
          "estimated_amount", "amount_quote", "injuries")


@dataclass
class Result:
    claim_id: str
    route: str
    reasons: list = field(default_factory=list)
    fields: dict = field(default_factory=dict)
    summary: str = ""
    flags: list = field(default_factory=list)
    valid_output: bool = False
    status: str = "AWAITING_HANDLER"
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: float = 0.0
    cost: float = 0.0


def as_dict(r: Result) -> dict:
    return asdict(r)


def clean(raw: dict) -> dict:
    out = {k: raw.get(k) for k in FIELDS}
    out["loss_type"] = str(out["loss_type"]).upper() if out["loss_type"] else None
    if out["loss_type"] not in LOSS_TYPES:
        out["loss_type"] = None
    try:
        out["estimated_amount"] = int(float(str(out["estimated_amount"]).replace(",", ""))) if out["estimated_amount"] is not None else None
    except ValueError:
        out["estimated_amount"] = None
    if out["injuries"] not in (True, False):
        out["injuries"] = None
    for k in ("policy_number", "vehicle_reg", "incident_date", "incident_date_quote", "amount_quote"):
        out[k] = str(out[k]) if out[k] not in (None, "", "null") else None
    return out


def process(claim: dict, gateway: Gateway, tracer: Tracer) -> Result:
    trace = tracer.new_trace()
    flags: list[str] = []
    output, completions = None, []
    with tracer.span(trace, "extract", claim_id=claim["claim_id"]) as span:
        for attempt in range(2):
            note = "" if attempt == 0 else "\n\nYour last reply was not valid JSON. Reply with the JSON object only."
            c = gateway.complete([{"role": "system", "content": SYSTEM},
                                  {"role": "user", "content": USER.format(text=claim["text"]) + note}], json_mode=True)
            completions.append(c)
            try:
                output = c.json()
                break
            except (ValueError, json.JSONDecodeError):
                flags.append("malformed_output")
        span["attempts"] = len(completions)
    usage = dict(tokens_in=sum(c.tokens_in for c in completions), tokens_out=sum(c.tokens_out for c in completions),
                 latency_ms=sum(c.latency_ms for c in completions), cost=sum(c.cost for c in completions))
    if output is None:
        return Result(claim["claim_id"], "ADJUSTER_REVIEW", ["invalid_model_output"], flags=flags + ["invalid_output"], **usage)
    fields = clean(output)
    with tracer.span(trace, "route", claim_id=claim["claim_id"]) as span:
        decided, reasons = route(fields, claim["text"])
        if fields.get("estimated_amount_checked") not in (None, fields.get("estimated_amount")):
            flags.append("model_misread_amount")
        if fields.get("incident_date_checked") not in (None, fields.get("incident_date")):
            flags.append("model_misread_date")
        span["route"], span["reasons"] = decided, reasons
    return Result(claim["claim_id"], decided, reasons, fields, str(output.get("summary", "")), flags, True, **usage)

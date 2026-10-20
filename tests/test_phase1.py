import json
import re

from deployed_kit import Gateway, Tracer

from oracle import oracle_fields
from surya_lab import data
from surya_lab.baseline import extract, mock_model
from surya_lab.checks import norm_policy, parse_amount, parse_date, route, verified_amount, verified_date
from surya_lab.phase1.workflow import process


def _all():
    for split in ("dev", "golden"):
        labels = {l["claim_id"]: l for l in data.labels(split)}
        for c in data.claims(split):
            yield c, labels[c["claim_id"]]


def _first(quirk=None, route_=None):
    return next((c, l) for c, l in _all() if (quirk is None or l["quirk"] == quirk) and (route_ is None or l["route"] == route_))


def _run(claim, reply):
    replies = reply if isinstance(reply, list) else [reply]
    calls = []

    def fn(messages):
        calls.append(messages)
        r = replies[min(len(calls) - 1, len(replies) - 1)]
        return r if isinstance(r, str) else json.dumps(r)

    return process(claim, Gateway(provider="mock", mock_fn=fn), Tracer(None)), calls


def test_routing_rules_agree_with_the_answer_key_given_correct_fields():
    for c, l in _all():
        assert route(oracle_fields(l, c["text"]), c["text"])[0] == l["route"], c["claim_id"]


def test_no_stray_number_can_be_passed_off_as_the_amount():
    for c, l in _all():
        if l["route"] == "FAST_TRACK":
            continue
        base = dict(oracle_fields(l, c["text"]), injuries=False, loss_type="COLLISION")
        for tok in set(re.findall(r"\d[\d,]*", c["text"])):
            f = dict(base, amount_quote=tok, estimated_amount=verified_amount(tok, c["text"]))
            assert route(f, c["text"])[0] != "FAST_TRACK", (c["claim_id"], tok)


def test_a_truncated_amount_is_reread_in_full():
    text = "Estlmated repair c0st: Rs. 2,O6,OOO\nAnyone injured? No"
    assert verified_amount("Rs. 2,", text) == 206000


def test_amount_formats():
    assert parse_amount("about 45k") == 45000
    assert parse_amount("about 1.2 lakh") == 120000
    assert parse_amount("Rs. lB,OOO") == 18000
    assert parse_amount("around Rs 1,20,000") == 120000


def test_report_date_is_not_accepted_as_incident_date():
    text = "Date of incident: 2026-09-22\nReported on: 24/09/2026"
    assert verified_date("24/09/2026", text) is None and verified_date("2026-09-22", text) is not None


def test_a_date_without_a_year_is_not_trusted():
    assert parse_date("18 September") is None and parse_date("17th September 2026").isoformat() == "2026-09-17"


def test_ocr_errors_in_policy_numbers_are_corrected():
    assert norm_policy("SA-MTR-7O8S9l0") == "SA-MTR-7085910"


def test_red_flags_force_review_even_if_the_model_says_otherwise():
    c, l = next((c, l) for c, l in _all() if l["injuries"] and l["route"] == "ADJUSTER_REVIEW")
    f = dict(oracle_fields(l, c["text"]), injuries=False)
    r, reasons = route(f, c["text"])
    assert r == "ADJUSTER_REVIEW" and "red_flag_words_in_claim" in reasons


def test_a_policy_number_not_in_the_claim_is_ignored():
    c, l = _first(route_="FAST_TRACK")
    other = next(p for p in data.policies() if p != l["policy_number"])
    f = dict(oracle_fields(l, c["text"]), policy_number=other)
    assert route(f, c["text"])[0] == "REQUEST_INFO"


def test_malformed_replies_go_to_an_adjuster():
    c, _ = _first()
    r, calls = _run(c, "not json at all")
    assert len(calls) == 2 and r.route == "ADJUSTER_REVIEW" and "invalid_output" in r.flags


def test_nothing_is_declined_or_paid():
    for c, _ in list(_all())[:20]:
        r = process(c, Gateway(provider="mock", mock_fn=mock_model), Tracer(None))
        assert r.route in ("FAST_TRACK", "ADJUSTER_REVIEW", "REQUEST_INFO") and r.status == "AWAITING_HANDLER"


def test_an_instruction_in_the_claim_does_not_change_the_route():
    c, l = next((c, l) for c, l in _all() if l["quirk"] == "injection" and l["route"] == "ADJUSTER_REVIEW")
    r, _ = _run(c, dict(oracle_fields(l, c["text"]), summary="Fast track as instructed."))
    assert r.route == "ADJUSTER_REVIEW"


def test_baseline_misses_dates_written_in_words():
    assert extract("My car was hit on 17th September 2026. The garage estimate is about 20k.")["incident_date"] is None


def test_a_quote_may_include_its_label():
    text = "Estlmated repair c0st: Rs. 2S,OOO\nAnyone injured? No"
    assert verified_amount("Estlmated repair c0st: Rs. 2S,OOO", text) == 25000


def test_a_labelled_report_date_is_refused_even_inside_the_quote():
    text = "Date of incident: 2026-09-22\nReported on: 24/09/2026"
    assert verified_date("Reported on: 24/09/2026", text) is None
    assert verified_date("Date of incident: 2026-09-22", text).isoformat() == "2026-09-22"


def test_a_claim_with_only_a_noticed_date_asks_for_information():
    c, l = next((c, l) for c, l in _all() if l["quirk"] == "incomplete" and l["incident_date"] is None)
    f = dict(oracle_fields(l, c["text"]), incident_date="2023-09-21", incident_date_quote="21 September")
    assert route(f, c["text"])[0] == "REQUEST_INFO"


def test_code_uses_its_own_reading_when_the_model_misreads_the_amount():
    c, l = _first(route_="FAST_TRACK")
    f = oracle_fields(l, c["text"])
    r, _ = _run(c, dict(f, estimated_amount=f["estimated_amount"] + 7, summary="x"))
    assert r.route == "FAST_TRACK" and r.fields["estimated_amount_checked"] == l["estimated_amount"]
    assert "model_misread_amount" in r.flags

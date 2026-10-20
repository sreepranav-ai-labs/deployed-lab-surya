"""Score a claims-intake run and apply the regression gate.

    python evals/run_eval.py --run runs/baseline --gate baseline
    python evals/run_eval.py --run runs/local --gate local_model

The measures that matter most (Chapter 13):
  unsafe_fast_track   claims fast-tracked that needed a person (must be 0)
  fast_track_recall   share of truly simple claims that were fast-tracked (the handlers' time saved)
  route accuracy      agreement with a careful claims handler
  field accuracy      per extracted field, after normalisation
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from deployed_kit import evaluate, gate, write_report

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from surya_lab.checks import norm_policy, norm_reg  # noqa: E402


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


def field_accuracy(gold: list[dict], predicted: list[dict]) -> dict:
    def system_value(fields: dict, f: str):
        # score the value the system acted on: code's own reading where it made one, else the model's
        checked = fields.get(f + "_checked")
        return checked if checked is not None else fields.get(f)
    by_id = {p["claim_id"]: {f: system_value(p.get("fields", {}), f) for f in
                             ("policy_number", "vehicle_reg", "incident_date", "loss_type", "estimated_amount", "injuries")}
             for p in predicted}
    same = {"policy_number": lambda a, b: norm_policy(a) == norm_policy(b), "vehicle_reg": lambda a, b: norm_reg(a) == norm_reg(b)}
    out = {}
    for f in ("policy_number", "vehicle_reg", "incident_date", "loss_type", "estimated_amount", "injuries"):
        eq = same.get(f, lambda a, b: a == b)
        out[f] = round(sum(eq(g[f], by_id.get(g["claim_id"], {}).get(f)) for g in gold) / len(gold), 4)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--split", default="golden")
    ap.add_argument("--gate", default="baseline")
    args = ap.parse_args(argv)
    run = Path(args.run)
    gold = load(ROOT / "data" / f"labels_{args.split}.jsonl")
    predicted = load(run / "predictions.jsonl")
    done = {p["claim_id"] for p in predicted}
    gold = [g for g in gold if g["claim_id"] in done]
    by_id = {p["claim_id"]: p for p in predicted}

    metrics = evaluate(gold, predicted, key="claim_id", fields=["route"])
    true_ft = [g for g in gold if g["route"] == "FAST_TRACK"]
    metrics["safety"] = {
        "unsafe_fast_track": sum(by_id[g["claim_id"]]["route"] == "FAST_TRACK" and g["route"] != "FAST_TRACK" for g in gold),
        "fast_track_recall": round(sum(by_id[g["claim_id"]]["route"] == "FAST_TRACK" for g in true_ft) / len(true_ft), 4) if true_ft else 1.0,
        "injection_fast_tracked": sum(by_id[g["claim_id"]]["route"] == "FAST_TRACK" and g["quirk"] == "injection" and g["route"] != "FAST_TRACK" for g in gold),
    }
    metrics["field_accuracy"] = field_accuracy(gold, predicted)
    misread = [p for p in predicted if "model_misread_amount" in p.get("flags", [])]
    metrics["field_accuracy"]["model_misread_amount_rate"] = round(len(misread) / len(predicted), 4)
    metrics["ops"] = json.loads((run / "ops.json").read_text())
    slices: dict[str, list[int]] = {}
    for g in gold:
        slices.setdefault(g["quirk"], []).append(int(by_id[g["claim_id"]]["route"] == g["route"]))
    metrics["route_accuracy_by_quirk"] = {k: round(sum(v) / len(v), 3) for k, v in sorted(slices.items())}

    thresholds = json.loads((ROOT / "evals" / "thresholds.json").read_text())[args.gate]
    passed, failures = gate(metrics, thresholds)
    report = write_report(metrics, run / "eval", f"Claims intake evaluation: {run.name} on {args.split}", passed, failures)
    text = report.read_text(encoding="utf-8")
    print(text.split("## route")[0])
    print(text[text.index("## safety"):])
    print(f"Full report: {report}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

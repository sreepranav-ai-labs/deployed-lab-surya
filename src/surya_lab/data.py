"""Load the synthetic claims data: policies, claims and answer keys."""

from __future__ import annotations

import csv
import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "data"


def read_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.open(encoding="utf-8")]


@lru_cache(maxsize=None)
def policies() -> dict[str, dict]:
    with (DATA / "policies.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        r["sum_insured"], r["excess"] = int(r["sum_insured"]), int(r["excess"])
    return {r["policy_number"]: r for r in rows}


def claims(split: str) -> list[dict]:
    return read_jsonl(DATA / f"claims_{split}.jsonl")


def labels(split: str) -> list[dict]:
    return read_jsonl(DATA / f"labels_{split}.jsonl")

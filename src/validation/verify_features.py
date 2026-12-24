"""Independently verify history features for a sample of Parquet origins."""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

FIELDS = ["nameOrig", "step", "amount", "prior_24h_count", "prior_24h_amount",
          "prior_all_count", "prior_24h_avg_amount", "amount_to_prior_avg"]


def verify(path, sample_origins=100):
    parquet = pq.ParquetFile(path)
    selected = set()
    for batch in parquet.iter_batches(columns=["nameOrig", "prior_all_count"]):
        for row in batch.to_pylist():
            if row["prior_all_count"] > 0:
                selected.add(row["nameOrig"])
                if len(selected) >= sample_origins:
                    break
        if len(selected) >= sample_origins:
            break
    events = defaultdict(list)
    for batch in parquet.iter_batches(columns=FIELDS):
        for row in batch.to_pylist():
            if row["nameOrig"] in selected:
                events[row["nameOrig"]].append(row)
    checked = 0
    for origin, rows in events.items():
        for row in rows:
            prior = [r for r in rows if r["step"] < row["step"]]
            recent = [r for r in prior if r["step"] >= row["step"] - 24]
            amount = sum(r["amount"] for r in recent)
            average = amount / len(recent) if recent else None
            ratio = row["amount"] / average if average else None
            expected = [len(recent), amount, len(prior), average, ratio]
            actual = [row[k] for k in FIELDS[3:]]
            for left, right in zip(actual, expected):
                if left is None or right is None:
                    match = left is right
                else:
                    match = math.isclose(left, right, rel_tol=1e-9, abs_tol=1e-8)
                if not match:
                    raise ValueError(f"History mismatch for origin {origin} at step {row['step']}")
            checked += 1
    return {"parquet_rows": parquet.metadata.num_rows, "origins_checked": len(events),
            "transactions_checked": checked}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--sample-origins", type=int, default=100)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if args.sample_origins < 1:
        parser.error("sample-origins must be positive")
    paths = sorted(args.input.glob("part-*.parquet")) if args.input.is_dir() else [args.input]
    if not paths:
        parser.error("No Parquet parts found")
    results = [verify(path, args.sample_origins) for path in paths]
    result = {"parts": len(paths), "sample_origins_per_part": args.sample_origins,
              **{key: sum(row[key] for row in results) for key in results[0]}}
    if args.report:
        with args.report.open("x", encoding="utf-8") as handle:
            json.dump(result, handle, indent=2)
            handle.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

"""Inspect balance movement assumptions by transaction type."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd


def inspect(path):
    totals = defaultdict(Counter)
    columns = ["type", "amount", "oldbalanceOrg", "newbalanceOrig",
               "oldbalanceDest", "newbalanceDest"]
    for chunk in pd.read_csv(path, usecols=columns, chunksize=250_000):
        for kind, group in chunk.groupby("type"):
            counts = totals[kind]
            counts["rows"] += len(group)
            origin_zero = group.oldbalanceOrg.eq(0) & group.newbalanceOrig.eq(0)
            counts["origin_both_zero"] += int(origin_zero.sum())
            counts["zero_amount"] += int(group.amount.eq(0).sum())
            for sign, label in [(1, "origin_plus"), (-1, "origin_minus")]:
                expected = group.oldbalanceOrg + sign * group.amount
                mismatch = ~np.isclose(expected, group.newbalanceOrig, atol=0.01, rtol=0)
                counts[label + "_mismatch"] += int(mismatch.sum())
                counts[label + "_mismatch_nonzero_origin"] += int((mismatch & ~origin_zero).sum())
            counts["destination_both_zero"] += int(
                (group.oldbalanceDest.eq(0) & group.newbalanceDest.eq(0)).sum())
            expected = group.oldbalanceDest + group.amount
            counts["destination_plus_mismatch"] += int((~np.isclose(
                expected, group.newbalanceDest, atol=0.01, rtol=0)).sum())
    return {key: dict(value) for key, value in sorted(totals.items())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--replace", action="store_true", help="Replace an existing report")
    args = parser.parse_args()
    result = inspect(args.input)
    with args.output.open("w" if args.replace else "x", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2)
        handle.write("\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

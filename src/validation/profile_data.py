"""Profile PaySim in chunks and write validated and quarantined CSV files."""
import argparse
import hashlib
import json
import logging
import sqlite3
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

FIELDS = [
    "step", "type", "amount", "nameOrig", "oldbalanceOrg", "newbalanceOrig",
    "nameDest", "oldbalanceDest", "newbalanceDest", "isFraud", "isFlaggedFraud",
]
NUMERIC = ["step", "amount", "oldbalanceOrg", "newbalanceOrig",
           "oldbalanceDest", "newbalanceDest", "isFraud", "isFlaggedFraud"]
TYPES = {"CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"}
LOG = logging.getLogger(__name__)


def validate_chunk(raw):
    """Return normalized values and a mask of rows failing structural checks."""
    frame = raw[FIELDS].apply(lambda column: column.str.strip())
    numbers = frame[NUMERIC].apply(pd.to_numeric, errors="coerce")
    finite = pd.Series(np.isfinite(numbers.to_numpy(dtype=float)).all(axis=1), index=frame.index)
    invalid = (~finite | (numbers < 0).any(axis=1)
               | ~numbers["step"].mod(1).eq(0)
               | ~numbers["isFraud"].isin([0, 1])
               | ~numbers["isFlaggedFraud"].isin([0, 1])
               | ~frame["type"].isin(TYPES)
               | frame[["nameOrig", "nameDest"]].eq("").any(axis=1))
    return frame, numbers, invalid


def balance_mismatches(frame, numbers):
    """Count diagnostic balance differences using a one-cent tolerance."""
    sign = frame["type"].map({"CASH_IN": 1, "CASH_OUT": -1, "DEBIT": -1,
                              "PAYMENT": -1, "TRANSFER": -1})
    expected = numbers["oldbalanceOrg"] + sign * numbers["amount"]
    origin = ~np.isclose(expected, numbers["newbalanceOrig"], atol=0.01, rtol=0)
    dest_scope = frame["type"].isin(["TRANSFER", "CASH_OUT"])
    dest_expected = numbers["oldbalanceDest"] + numbers["amount"]
    dest = dest_scope & ~np.isclose(dest_expected, numbers["newbalanceDest"], atol=0.01, rtol=0)
    return int(origin.sum()), int(dest_scope.sum()), int(dest.sum())


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def chunks(path, size):
    return pd.read_csv(path, dtype=str, keep_default_na=False, chunksize=size)


def row_hashes(frame):
    return pd.util.hash_pandas_object(frame[FIELDS], index=False).astype("uint64")


def count_exact_duplicates(path, size, db):
    """Verify hash collisions against full parsed rows in a second pass if needed."""
    candidates = {int.from_bytes(row[0], "little") for row in
                  db.execute("SELECT h FROM hashes WHERE n > 1")}
    if not candidates:
        return 0
    seen = set()
    duplicates = 0
    for raw in chunks(path, size):
        hashes = row_hashes(raw)
        for values in raw.loc[hashes.isin(candidates), FIELDS].itertuples(index=False, name=None):
            if values in seen:
                duplicates += 1
            else:
                seen.add(values)
    return duplicates


def profile(path, output, reports, size=100_000):
    if size < 1:
        raise ValueError("Chunk size must be positive")
    header = pd.read_csv(path, nrows=0).columns.tolist()
    if header != FIELDS:
        raise ValueError(f"Unexpected CSV header: {header}")
    output.mkdir(parents=True, exist_ok=True)
    reports.mkdir(parents=True, exist_ok=True)
    clean = output / "transactions_clean.csv"
    quarantine = output / "transactions_quarantine.csv"
    # Refuse to replace previous outputs so interrupted or reviewed runs remain available.
    if any(p.exists() for p in [clean, quarantine, reports / "data_quality_summary.json",
                                reports / "data_quality_report.md"]):
        raise FileExistsError("Outputs already exist; choose new output and report directories")
    counts, nulls, by_type = Counter(), Counter(), Counter()
    fraud_by_type = Counter()
    minimum, maximum = None, None
    with tempfile.TemporaryDirectory() as temp:
        db = sqlite3.connect(str(Path(temp) / "hashes.sqlite"))
        try:
            db.execute("CREATE TABLE hashes (h BLOB PRIMARY KEY, n INTEGER NOT NULL) WITHOUT ROWID")
            for index, raw in enumerate(chunks(path, size)):
                hashes = row_hashes(raw).value_counts()
                db.executemany(
                    "INSERT INTO hashes VALUES (?, ?) ON CONFLICT(h) DO UPDATE SET n=n+excluded.n",
                    ((int(h).to_bytes(8, "little"), int(n)) for h, n in hashes.items()),
                )
                db.commit()
                nulls.update({c: int(raw[c].eq("").sum()) for c in FIELDS})
                frame, numbers, invalid = validate_chunk(raw)
                counts["rows"] += len(raw)
                counts["invalid"] += int(invalid.sum())
                valid = frame.loc[~invalid]
                nums = numbers.loc[~invalid]
                counts["valid"] += len(valid)
                counts["fraud"] += int(nums["isFraud"].sum())
                by_type.update(valid["type"].value_counts().to_dict())
                fraud_by_type.update(valid.loc[nums["isFraud"].eq(1), "type"].value_counts().to_dict())
                if len(valid):
                    lo, hi = int(nums["step"].min()), int(nums["step"].max())
                    minimum = lo if minimum is None else min(minimum, lo)
                    maximum = hi if maximum is None else max(maximum, hi)
                origin, scope, dest = balance_mismatches(valid, nums)
                counts["origin_balance_mismatches"] += origin
                counts["destination_checked"] += scope
                counts["destination_balance_mismatches"] += dest
                valid.to_csv(clean, mode="a", header=index == 0, index=False)
                frame.loc[invalid].to_csv(quarantine, mode="a", header=index == 0, index=False)
                LOG.info("Processed %s rows", counts["rows"])
            counts["exact_duplicate_rows"] = count_exact_duplicates(path, size, db)
        finally:
            db.close()
    if not counts["rows"]:
        raise ValueError("Input contains no transaction rows")
    summary = {
        "source_file": path.name, "sha256": checksum(path), "columns": FIELDS,
        "counts": dict(counts), "empty_raw_fields": dict(nulls),
        "valid_type_counts": dict(sorted(by_type.items())),
        "valid_fraud_by_type": dict(sorted(fraud_by_type.items())),
        "valid_step_min": minimum, "valid_step_max": maximum,
        "notes": [
            "Counts by type and fraud refer to structurally valid rows.",
            "Exact duplicates are counted on parsed raw strings and retained.",
            "Balance checks are diagnostics with absolute tolerance 0.01; rows are retained.",
            "Destination check covers TRANSFER and CASH_OUT only.",
            "Numeric types are validated by parsing; cleaned CSV retains normalized text.",
        ],
    }
    (reports / "data_quality_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    lines = ["# Data quality report", "", f"Source: `{path.name}`", "",
             f"SHA-256: `{summary['sha256']}`", "", "## Counts", "",
             "| Check | Count |", "|---|---:|"]
    lines += [f"| {key} | {value:,} |" for key, value in sorted(counts.items())]
    lines += ["", "## Valid transactions by type", "", "| Type | Transactions | Fraud labels |",
              "|---|---:|---:|"]
    lines += [f"| {key} | {value:,} | {fraud_by_type[key]:,} |" for key, value in sorted(by_type.items())]
    lines += ["", f"Valid step range {minimum}–{maximum}.", "", "## Notes", ""]
    lines += [f"- {note}" for note in summary["notes"]]
    lines += ["", "## Empty raw fields", ""]
    lines += [f"- `{key}` — {value:,}" for key, value in nulls.items()]
    (reports / "data_quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", type=Path, default=Path("data/processed"))
    parser.add_argument("--reports", type=Path, default=Path("reports"))
    parser.add_argument("--chunk-size", type=int, default=100_000)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    result = profile(args.input, args.output, args.reports, args.chunk_size)
    print(json.dumps(result["counts"], indent=2))


if __name__ == "__main__":
    main()

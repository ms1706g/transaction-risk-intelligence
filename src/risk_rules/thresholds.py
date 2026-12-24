"""Select explainable rule thresholds on training and validation periods only."""
import argparse
import json
import logging
import math
from pathlib import Path

import numpy as np
import pyarrow.dataset as ds
import pyarrow.compute as pc

LOG = logging.getLogger(__name__)
FEATURE_COLUMNS = ["step", "amount", "prior_24h_count", "amount_to_prior_avg",
                   "isFraud", "isFlaggedFraud"]


def threshold_candidates(values, percentiles):
    finite = np.asarray(values, dtype=np.float64)
    finite = finite[np.isfinite(finite)]
    if finite.size == 0:
        return []
    candidates = np.quantile(finite, np.asarray(percentiles) / 100.0, method="higher")
    return sorted(set(float(value) for value in candidates)) + [None]


def confusion(labels, predictions):
    labels = np.asarray(labels, dtype=bool)
    predictions = np.asarray(predictions, dtype=bool)
    tp = int(np.count_nonzero(labels & predictions))
    fp = int(np.count_nonzero(~labels & predictions))
    fn = int(np.count_nonzero(labels & ~predictions))
    tn = int(np.count_nonzero(~labels & ~predictions))
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = (2 * precision * recall / (precision + recall)
          if precision is not None and recall is not None and precision + recall else 0.0)
    fpr = fp / (fp + tn) if fp + tn else None
    return {"tp": tp, "fp": fp, "tn": tn, "fn": fn, "precision": precision,
            "recall": recall, "f1": f1, "false_positive_rate": fpr,
            "alerts": tp + fp, "rows": tp + fp + tn + fn}


def choose_rule(candidates, evaluate, max_alerts):
    """Maximize validation recall within a fixed review budget, with deterministic ties."""
    eligible = []
    for threshold in candidates:
        metrics = evaluate(threshold)
        if metrics["alerts"] <= max_alerts:
            eligible.append((metrics, threshold))
    if not eligible:
        raise ValueError("No threshold candidates satisfy the review budget")
    metrics, threshold = max(
        eligible,
        key=lambda item: (item[0]["recall"] or 0.0, item[0]["precision"] or 0.0,
                          -item[0]["alerts"],
                          float("inf") if item[1] is None else float(item[1])),
    )
    return threshold, metrics


def apply_strategies(values, selected):
    """Apply frozen strategy thresholds to one time slice without reading its labels."""
    amount_threshold = selected["amount"]["threshold"]
    frequency_threshold = selected["frequency"]["threshold"]
    ratio_threshold = selected["behaviour"]["threshold"]
    amount = (np.zeros(len(values["amount"]), dtype=bool) if amount_threshold is None
              else values["amount"] >= amount_threshold)
    frequency = (np.zeros(len(values["amount"]), dtype=bool) if frequency_threshold is None
                 else values["prior_24h_count"] >= frequency_threshold)
    ratio = (np.zeros(len(values["amount"]), dtype=bool) if ratio_threshold is None else
             np.isfinite(values["amount_to_prior_avg"])
             & (values["amount_to_prior_avg"] >= ratio_threshold))
    combined_score = amount.astype("int8") + frequency.astype("int8") + ratio.astype("int8")
    return {
        "amount": amount,
        "frequency": frequency,
        "behaviour": ratio,
        "combined": combined_score >= selected["combined"]["threshold"],
    }


def select_thresholds(path, train_end=520, validation_end=594, budget_rate=0.01):
    if not 0 < budget_rate <= 1:
        raise ValueError("Review budget rate must be in (0, 1]")
    if train_end >= validation_end:
        raise ValueError("Training must end before validation")
    dataset = ds.dataset(str(path), format="parquet")
    missing = set(FEATURE_COLUMNS) - set(dataset.schema.names)
    if missing:
        raise ValueError(f"Missing required Parquet columns: {sorted(missing)}")

    amounts, ratios = [], []
    train_rows = 0
    for batch in dataset.scanner(columns=["step", "amount", "amount_to_prior_avg"],
                                 batch_size=100_000).to_batches():
        table = batch.filter(pc.less_equal(batch.column("step"), train_end))
        if not table.num_rows:
            continue
        train_rows += table.num_rows
        amounts.append(table.column("amount").to_numpy(zero_copy_only=False))
        values = table.column("amount_to_prior_avg").to_numpy(zero_copy_only=False)
        ratios.append(values[np.isfinite(values)])
    if not train_rows or not amounts:
        raise ValueError("No training rows found in the configured step range")
    training_amounts = np.concatenate(amounts)
    training_ratios = np.concatenate(ratios) if ratios else np.array([], dtype=float)
    amount_candidates = threshold_candidates(training_amounts, [99, 99.5, 99.9])
    frequency_candidates = [1, 2, 3, 5, 10, None]
    ratio_candidates = threshold_candidates(training_ratios, [95, 99, 99.5])
    if not amount_candidates or not ratio_candidates:
        raise ValueError("Insufficient training values for amount or behaviour thresholds")
    del amounts, ratios, training_amounts, training_ratios

    validation = {name: [] for name in FEATURE_COLUMNS}
    validation_filter = ((ds.field("step") > train_end)
                         & (ds.field("step") <= validation_end))
    for batch in dataset.scanner(columns=FEATURE_COLUMNS, filter=validation_filter,
                                 batch_size=100_000).to_batches():
        steps = batch.column("step").to_numpy(zero_copy_only=False)
        selected = (steps > train_end) & (steps <= validation_end)
        if not selected.any():
            continue
        for name in FEATURE_COLUMNS:
            validation[name].append(batch.column(name).to_numpy(zero_copy_only=False)[selected])
    if not validation["step"]:
        raise ValueError("No validation rows found in the configured step range")
    values = {name: np.concatenate(chunks) for name, chunks in validation.items()}
    labels = values["isFraud"] == 1
    max_alerts = math.floor(labels.size * budget_rate)

    def metrics_for(predictions):
        return confusion(labels, predictions)

    amount_rule = lambda threshold: (np.zeros(labels.size, dtype=bool) if threshold is None
                                     else values["amount"] >= threshold)
    frequency_rule = lambda threshold: (np.zeros(labels.size, dtype=bool) if threshold is None
                                        else values["prior_24h_count"] >= threshold)
    ratio_rule = lambda threshold: (np.zeros(labels.size, dtype=bool) if threshold is None else
        np.isfinite(values["amount_to_prior_avg"]) & (values["amount_to_prior_avg"] >= threshold))
    selected = {}
    for name, candidates, rule in [
        ("amount", amount_candidates, amount_rule),
        ("frequency", frequency_candidates, frequency_rule),
        ("behaviour", ratio_candidates, ratio_rule),
    ]:
        threshold, metrics = choose_rule(candidates, lambda value: metrics_for(rule(value)), max_alerts)
        selected[name] = {"threshold": threshold, "validation": metrics,
                          "candidates": candidates}
    score = (amount_rule(selected["amount"]["threshold"]).astype("int8")
             + frequency_rule(selected["frequency"]["threshold"]).astype("int8")
             + ratio_rule(selected["behaviour"]["threshold"]).astype("int8"))
    combined_threshold, combined_metrics = choose_rule(
        [1, 2, 3, 4], lambda value: metrics_for(score >= value), max_alerts)
    selected["combined"] = {"threshold": combined_threshold, "validation": combined_metrics,
                            "signals": ["amount", "prior_24h_count", "amount_to_prior_avg"]}

    existing_flag = metrics_for(values["isFlaggedFraud"] == 1)
    return {
        "source": str(path),
        "split": {"training_steps": [1, train_end],
                  "validation_steps": [train_end + 1, validation_end],
                  "test_steps": [validation_end + 1, None],
                  "training_rows": train_rows, "validation_rows": int(labels.size),
                  "test_labels_read": False},
        "selection": {
            "rule": "Maximize validation recall subject to an illustrative review cap.",
            "validation_review_budget_rate": budget_rate, "max_validation_alerts": max_alerts,
            "tie_break": "Higher precision, then fewer alerts, then higher threshold.",
            "amount_quantiles_from_training_only": [99, 99.5, 99.9],
            "ratio_quantiles_from_training_only": [95, 99, 99.5],
            "frequency_candidates": frequency_candidates,
        },
        "strategies": selected,
        "existing_simulator_flag_validation": existing_flag,
        "limitations": [
            "The review cap is an illustrative project assumption, not an industry benchmark.",
            "Validation labels select thresholds. Final reported performance must use the untouched test steps.",
            "PaySim labels occur only in CASH_OUT and TRANSFER, so type was excluded as a rule signal.",
            "Post-transaction balances were excluded because balance fields are inconsistent.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--train-end", type=int, default=520)
    parser.add_argument("--validation-end", type=int, default=594)
    parser.add_argument("--budget-rate", type=float, default=0.01)
    parser.add_argument("--output", type=Path, default=Path("reports/risk_thresholds.json"))
    parser.add_argument("--validation-csv", type=Path, default=Path("reports/strategy_validation.csv"))
    args = parser.parse_args()
    if args.output.exists() or args.validation_csv.exists():
        raise FileExistsError("Output exists. Choose new output paths.")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    result = select_thresholds(args.input, args.train_end, args.validation_end, args.budget_rate)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.validation_csv.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    rows = []
    for strategy, details in result["strategies"].items():
        rows.append({"strategy": strategy, "threshold": details["threshold"], **details["validation"]})
    import pandas as pd
    pd.DataFrame(rows).to_csv(args.validation_csv, index=False)
    print(json.dumps({"split": result["split"], "selection": result["selection"],
                      "strategies": result["strategies"]}, indent=2))


if __name__ == "__main__":
    main()

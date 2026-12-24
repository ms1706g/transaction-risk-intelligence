"""Evaluate frozen risk rules on the untouched chronological test period."""
import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
import pyarrow.dataset as ds

from src.risk_rules.thresholds import apply_strategies, confusion, select_thresholds

FEATURE_COLUMNS = ["step", "amount", "prior_24h_count", "amount_to_prior_avg"]
TEST_COLUMNS = FEATURE_COLUMNS + ["isFraud", "isFlaggedFraud"]
DEFAULT_BUDGETS = [0.005, 0.01, 0.02, 0.05]


def read_test_slice(path, validation_end):
    dataset = ds.dataset(str(path), format="parquet")
    missing = set(TEST_COLUMNS) - set(dataset.schema.names)
    if missing:
        raise ValueError(f"Missing required Parquet columns: {sorted(missing)}")
    feature_chunks = {name: [] for name in FEATURE_COLUMNS}
    label_chunks = []
    flag_chunks = []
    test_filter = ds.field("step") > validation_end
    for batch in dataset.scanner(columns=TEST_COLUMNS, filter=test_filter,
                                 batch_size=100_000).to_batches():
        for name in FEATURE_COLUMNS:
            feature_chunks[name].append(batch.column(name).to_numpy(zero_copy_only=False))
        label_chunks.append(batch.column("isFraud").to_numpy(zero_copy_only=False))
        flag_chunks.append(batch.column("isFlaggedFraud").to_numpy(zero_copy_only=False))
    if not label_chunks:
        raise ValueError("No rows found in the configured test period")
    values = {name: np.concatenate(chunks) for name, chunks in feature_chunks.items()}
    labels = np.concatenate(label_chunks) == 1
    simulator_flag = np.concatenate(flag_chunks) == 1
    return values, labels, simulator_flag


def metrics_for(values, labels, selected):
    predictions = apply_strategies(values, selected)
    return {name: confusion(labels, prediction) for name, prediction in predictions.items()}


def csv_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError(f"No rows to write to {path}")
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def evaluate(path, thresholds_path, test_output, sensitivity_output, json_output,
             train_end=520, validation_end=594, budgets=DEFAULT_BUDGETS):
    outputs = [Path(test_output), Path(sensitivity_output), Path(json_output)]
    existing = [str(target) for target in outputs if target.exists()]
    if existing:
        raise FileExistsError(f"Refusing to replace existing outputs: {', '.join(existing)}")

    frozen = json.loads(Path(thresholds_path).read_text(encoding="utf-8"))
    frozen_budget = float(frozen["selection"]["validation_review_budget_rate"])
    threshold_sets = []
    seen = set()
    for budget in budgets:
        budget = float(budget)
        if not 0 < budget <= 1:
            raise ValueError("Review budgets must be in (0, 1]")
        key = round(budget, 10)
        if key in seen:
            continue
        seen.add(key)
        if math.isclose(budget, frozen_budget, rel_tol=0, abs_tol=1e-10):
            selected = frozen["strategies"]
            source = "frozen Milestone 5 thresholds"
        else:
            recalculated = select_thresholds(path, train_end, validation_end, budget)
            selected = recalculated["strategies"]
            source = "training and validation only"
        threshold_sets.append({"budget_rate": budget, "source": source,
                               "strategies": selected})
    if not any(math.isclose(item["budget_rate"], frozen_budget, rel_tol=0, abs_tol=1e-10)
               for item in threshold_sets):
        threshold_sets.append({"budget_rate": frozen_budget,
                               "source": "frozen Milestone 5 thresholds",
                               "strategies": frozen["strategies"]})

    # Threshold selection is complete before the test slice or its labels are read.
    values, labels, simulator_flag = read_test_slice(path, validation_end)
    test_metrics = metrics_for(values, labels, frozen["strategies"])
    test_metrics["existing_simulator_flag"] = confusion(labels, simulator_flag)

    test_rows = []
    sensitivity_rows = []
    for item in threshold_sets:
        results = metrics_for(values, labels, item["strategies"])
        for name, details in item["strategies"].items():
            validation = details.get("validation", {})
            test = results[name]
            sensitivity_rows.append({
                "validation_budget_rate": item["budget_rate"],
                "strategy": name,
                "threshold": details["threshold"],
                "validation_alerts": validation.get("alerts"),
                "validation_recall": validation.get("recall"),
                "test_alerts": test["alerts"],
                "test_alert_rate": test["alerts"] / test["rows"] if test["rows"] else None,
                "test_tp": test["tp"], "test_fp": test["fp"],
                "test_tn": test["tn"], "test_fn": test["fn"],
                "test_precision": test["precision"], "test_recall": test["recall"],
                "test_f1": test["f1"],
                "test_false_positive_rate": test["false_positive_rate"],
            })
        if math.isclose(item["budget_rate"], frozen_budget, rel_tol=0, abs_tol=1e-10):
            for name, test in results.items():
                test_rows.append({"strategy": name,
                                  "threshold": item["strategies"][name]["threshold"], **test})
    test_rows.append({"strategy": "existing_simulator_flag", "threshold": None,
                      **test_metrics["existing_simulator_flag"]})

    summary = {
        "source": str(path),
        "thresholds": str(thresholds_path),
        "split": {"training_steps": [1, train_end],
                  "validation_steps": [train_end + 1, validation_end],
                  "test_steps": [validation_end + 1, None],
                  "test_rows": int(labels.size),
                  "test_labels_used_for_threshold_selection": False},
        "frozen_validation_budget_rate": frozen_budget,
        "frozen_threshold_test_metrics": test_metrics,
        "review_cap_sensitivity": [
            {"validation_budget_rate": item["budget_rate"], "source": item["source"],
             "thresholds": {name: detail["threshold"]
                            for name, detail in item["strategies"].items()}}
            for item in threshold_sets
        ],
        "interpretation": [
            "Thresholds are selected using training and validation labels only.",
            "The test slice is evaluated after all candidate threshold sets are frozen.",
            "Review-cap scenarios are project assumptions, not operational capacity claims.",
        ],
    }
    csv_rows(Path(test_output), test_rows)
    csv_rows(Path(sensitivity_output), sensitivity_rows)
    Path(json_output).parent.mkdir(parents=True, exist_ok=True)
    Path(json_output).write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--thresholds", type=Path, default=Path("reports/risk_thresholds.json"))
    parser.add_argument("--train-end", type=int, default=520)
    parser.add_argument("--validation-end", type=int, default=594)
    parser.add_argument("--budget-rates", type=float, nargs="+", default=DEFAULT_BUDGETS)
    parser.add_argument("--test-output", type=Path, default=Path("reports/strategy_test.csv"))
    parser.add_argument("--sensitivity-output", type=Path,
                        default=Path("reports/review_cap_sensitivity.csv"))
    parser.add_argument("--json-output", type=Path, default=Path("reports/test_evaluation.json"))
    args = parser.parse_args()
    result = evaluate(args.input, args.thresholds, args.test_output, args.sensitivity_output,
                      args.json_output, args.train_end, args.validation_end, args.budget_rates)
    print(json.dumps({"split": result["split"],
                      "frozen_threshold_test_metrics": result["frozen_threshold_test_metrics"],
                      "review_cap_sensitivity": result["review_cap_sensitivity"]}, indent=2))


if __name__ == "__main__":
    main()

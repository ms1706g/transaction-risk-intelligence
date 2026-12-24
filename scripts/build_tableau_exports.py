"""Build identifier-free Tableau CSVs from validated BigQuery result exports."""
import argparse
import csv
import json
import shutil
from pathlib import Path


def read_one(path):
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 1:
        raise ValueError(f"Expected one data row in {path}, got {len(rows)}")
    return rows[0]


def copy_export(source, destination):
    if not source.is_file():
        raise FileNotFoundError(f"Required BigQuery result is missing: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)


def combine_type_tables(type_path, concentration_path, destination):
    with type_path.open(newline="", encoding="utf-8-sig") as handle:
        type_rows = list(csv.DictReader(handle))
    with concentration_path.open(newline="", encoding="utf-8-sig") as handle:
        concentration_rows = list(csv.DictReader(handle))
    by_type = {row["transaction_type"]: row for row in concentration_rows}
    rows = []
    for row in type_rows:
        extra = by_type.get(row["transaction_type"])
        if extra is None:
            raise ValueError(f"No concentration result for {row['transaction_type']}")
        rows.append({**row, "transaction_share": extra["transaction_share"],
                     "fraud_label_share": extra["fraud_label_share"]})
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def write_kpi(path, quality_path, amount_path, strategy_path):
    quality = read_one(quality_path)
    with amount_path.open(newline="", encoding="utf-8-sig") as handle:
        amount_rows = list(csv.DictReader(handle))
    with strategy_path.open(newline="", encoding="utf-8-sig") as handle:
        strategy_rows = list(csv.DictReader(handle))
    amount = next(row for row in strategy_rows if row["strategy"] == "amount")
    simulator = next(row for row in strategy_rows if row["strategy"] == "existing_simulator_flag")
    total = int(quality["transactions"])
    labels = int(quality["fraud_labels"])
    fraudulent_amount = sum(float(row["labelled_amount"]) for row in amount_rows)
    row = {
        "full_transactions": total,
        "full_fraud_labels": labels,
        "full_fraud_label_rate": labels / total,
        "full_labelled_amount": fraudulent_amount,
        "test_transactions": int(amount["rows"]),
        "test_fraud_labels": int(amount["tp"]) + int(amount["fn"]),
        "test_amount_rule_threshold": amount["threshold"],
        "test_amount_rule_alerts": int(amount["alerts"]),
        "test_amount_rule_alert_rate": int(amount["alerts"]) / int(amount["rows"]),
        "test_amount_rule_true_positives": int(amount["tp"]),
        "test_amount_rule_false_positives": int(amount["fp"]),
        "test_amount_rule_missed_labels": int(amount["fn"]),
        "test_amount_rule_precision": amount["precision"],
        "test_amount_rule_recall": amount["recall"],
        "test_amount_rule_f1": amount["f1"],
        "test_simulator_flag_alerts": int(simulator["alerts"]),
        "test_simulator_flag_recall": simulator["recall"],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(row))
        writer.writeheader()
        writer.writerow(row)


def build(bigquery_dir, reports_dir, output_dir):
    bigquery_dir, reports_dir, output_dir = map(Path, (bigquery_dir, reports_dir, output_dir))
    output_dir.mkdir(parents=True, exist_ok=True)
    exports = {
        "transaction_type.csv": bigquery_dir / "analysis_01.csv",
        "amount_bands.csv": bigquery_dir / "analysis_02.csv",
        "prior_activity.csv": bigquery_dir / "analysis_04.csv",
        "amount_percentile.csv": bigquery_dir / "analysis_05.csv",
        "balance_diagnostics.csv": bigquery_dir / "analysis_07.csv",
        "daily_trends.csv": bigquery_dir / "analysis_08.csv",
        "risk_concentration.csv": bigquery_dir / "analysis_09.csv",
        "hourly_gaps.csv": bigquery_dir / "analysis_10.csv",
        "origin_activity_bands.csv": bigquery_dir / "origin_activity_bands.csv",
        "strategy_test.csv": reports_dir / "strategy_test.csv",
        "review_cap_sensitivity.csv": reports_dir / "review_cap_sensitivity.csv",
    }
    for name, source in exports.items():
        copy_export(source, output_dir / name)
    combine_type_tables(bigquery_dir / "analysis_01.csv", bigquery_dir / "analysis_09.csv",
                        output_dir / "type_risk.csv")
    write_kpi(output_dir / "executive_kpis.csv", bigquery_dir / "quality.csv",
              bigquery_dir / "analysis_02.csv", reports_dir / "strategy_test.csv")
    manifest = {
        "row_level_identifiers_included": False,
        "tables": {name: str(output_dir / name)
                   for name in [*exports, "type_risk.csv", "executive_kpis.csv"]},
        "source_counts": json.loads((reports_dir / "spark_full_summary.json").read_text(encoding="utf-8")),
    }
    manifest_path = output_dir.parent / "export_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bigquery-dir", type=Path, default=Path("reports/bigquery"))
    parser.add_argument("--reports-dir", type=Path, default=Path("reports"))
    parser.add_argument("--output-dir", type=Path, default=Path("dashboards/tableau/data"))
    args = parser.parse_args()
    manifest = build(args.bigquery_dir, args.reports_dir, args.output_dir)
    print(f"Tableau exports built; manifest: {manifest}")


if __name__ == "__main__":
    main()

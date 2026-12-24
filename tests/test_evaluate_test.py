import json

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from src.risk_rules.evaluate_test import evaluate, read_test_slice


def write_test_parquet(path):
    table = pa.table({
        "step": pa.array([594, 595, 596], type=pa.int32()),
        "amount": pa.array([500.0, 150.0, 50.0], type=pa.float64()),
        "prior_24h_count": pa.array([9, 0, 2], type=pa.int64()),
        "amount_to_prior_avg": pa.array([8.0, 2.0, None], type=pa.float64()),
        "isFraud": pa.array([1, 1, 0], type=pa.int32()),
        "isFlaggedFraud": pa.array([0, 0, 1], type=pa.int32()),
    })
    pq.write_table(table, path)


def frozen_thresholds(path):
    path.write_text(json.dumps({
        "selection": {"validation_review_budget_rate": 0.01},
        "strategies": {
            "amount": {"threshold": 100.0, "validation": {"alerts": 1, "recall": 0.5}},
            "frequency": {"threshold": None, "validation": {"alerts": 0, "recall": 0.0}},
            "behaviour": {"threshold": 5.0, "validation": {"alerts": 1, "recall": 0.0}},
            "combined": {"threshold": 1, "validation": {"alerts": 1, "recall": 0.5}},
        },
    }), encoding="utf-8")


def test_read_test_slice_excludes_validation_step(tmp_path):
    parquet = tmp_path / "features.parquet"
    write_test_parquet(parquet)

    values, labels, simulator_flag = read_test_slice(parquet, validation_end=594)

    assert values["step"].tolist() == [595, 596]
    assert labels.tolist() == [True, False]
    assert simulator_flag.tolist() == [False, True]


def test_evaluate_writes_frozen_test_metrics_and_sensitivity(tmp_path):
    parquet = tmp_path / "features.parquet"
    thresholds = tmp_path / "thresholds.json"
    write_test_parquet(parquet)
    frozen_thresholds(thresholds)
    test_output = tmp_path / "strategy_test.csv"
    sensitivity_output = tmp_path / "sensitivity.csv"
    json_output = tmp_path / "evaluation.json"

    result = evaluate(parquet, thresholds, test_output, sensitivity_output, json_output,
                      train_end=520, validation_end=594, budgets=[0.01])

    assert result["split"]["test_rows"] == 2
    assert result["split"]["test_labels_used_for_threshold_selection"] is False
    assert result["frozen_threshold_test_metrics"]["amount"]["tp"] == 1
    assert result["frozen_threshold_test_metrics"]["amount"]["fp"] == 0
    assert result["frozen_threshold_test_metrics"]["amount"]["fn"] == 0
    assert result["frozen_threshold_test_metrics"]["existing_simulator_flag"]["fp"] == 1
    assert test_output.exists() and sensitivity_output.exists() and json_output.exists()
    assert json.loads(json_output.read_text(encoding="utf-8"))["split"]["test_rows"] == 2

    with pytest.raises(FileExistsError, match="Refusing to replace"):
        evaluate(parquet, thresholds, test_output, sensitivity_output, json_output,
                 train_end=520, validation_end=594, budgets=[0.01])

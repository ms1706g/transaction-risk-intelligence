import pyarrow as pa
import pyarrow.parquet as pq
import numpy as np

from src.risk_rules.thresholds import apply_strategies, choose_rule, confusion, select_thresholds


def test_confusion_handles_empty_alerts_and_no_positive_labels():
    result = confusion([False, False], [False, False])
    assert result["tn"] == 2
    assert result["tp"] == result["fp"] == result["fn"] == 0
    assert result["precision"] is None
    assert result["recall"] is None
    assert result["false_positive_rate"] == 0


def test_threshold_selection_respects_budget_and_leaves_test_unread(tmp_path):
    rows = []
    for step in range(1, 501):
        rows.append((step, float(step), step % 4, float(step % 100 + 1), 0, 0))
    for offset in range(200):
        step = 521 + offset // 3
        amount = float(1000 if offset % 50 == 0 else 1 + offset % 20)
        ratio = float(100 if offset % 40 == 0 else 1 + offset % 20)
        fraud = int(offset % 50 == 0)
        rows.append((step, amount, int(offset % 5 == 0), ratio, fraud, 0))
    for step in range(595, 600):
        rows.append((step, 1e9, 999, 1e9, 1, 1))
    path = tmp_path / "features.parquet"
    table = pa.table({
        "step": pa.array([r[0] for r in rows], type=pa.int32()),
        "amount": pa.array([r[1] for r in rows], type=pa.float64()),
        "prior_24h_count": pa.array([r[2] for r in rows], type=pa.int64()),
        "amount_to_prior_avg": pa.array([r[3] for r in rows], type=pa.float64()),
        "isFraud": pa.array([r[4] for r in rows], type=pa.int32()),
        "isFlaggedFraud": pa.array([r[5] for r in rows], type=pa.int32()),
    })
    pq.write_table(table, path)
    result = select_thresholds(path, train_end=520, validation_end=594, budget_rate=0.01)
    assert result["split"]["training_rows"] == 500
    assert result["split"]["validation_rows"] == 200
    assert result["split"]["test_labels_read"] is False
    amount_threshold = result["strategies"]["amount"]["threshold"]
    assert amount_threshold is None or amount_threshold <= 500
    for strategy in result["strategies"].values():
        assert strategy["validation"]["alerts"] <= 2


def test_choose_rule_uses_review_cap():
    candidates = [1, 2, 3]
    metrics = {1: {"recall": 1.0, "precision": 0.1, "alerts": 100},
               2: {"recall": 0.8, "precision": 0.6, "alerts": 10},
               3: {"recall": 0.5, "precision": 1.0, "alerts": 2}}
    threshold, selected = choose_rule(candidates, metrics.__getitem__, max_alerts=10)
    assert threshold == 2
    assert selected["alerts"] == 10


def test_apply_strategies_uses_frozen_thresholds_without_labels():
    selected = {
        "amount": {"threshold": 100.0},
        "frequency": {"threshold": None},
        "behaviour": {"threshold": 5.0},
        "combined": {"threshold": 2},
    }
    values = {"amount": np.array([101.0, 50.0]), "prior_24h_count": np.array([0, 0]),
              "amount_to_prior_avg": np.array([6.0, np.nan])}
    result = apply_strategies(values, selected)
    assert result["amount"].tolist() == [True, False]
    assert result["frequency"].tolist() == [False, False]
    assert result["behaviour"].tolist() == [True, False]
    assert result["combined"].tolist() == [True, False]

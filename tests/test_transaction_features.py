import importlib.util
import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.getenv("RUN_SPARK_TESTS") != "1",
                                reason="Set RUN_SPARK_TESTS=1 to run local Spark tests")


def load_pipeline():
    path = Path(__file__).resolve().parents[1] / "pyspark/transaction_processing.py"
    spec = importlib.util.spec_from_file_location("transaction_processing", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_history_excludes_same_hour_and_respects_lookback():
    from pyspark.sql import SparkSession

    pipeline = load_pipeline()
    spark = (SparkSession.builder.master("local[2]").appName("history-test")
             .config("spark.sql.shuffle.partitions", "2")
             .config("spark.ui.enabled", "false").getOrCreate())
    try:
        data = [("A", 1, 10.0), ("A", 1, 20.0), ("A", 2, 30.0),
                ("A", 25, 40.0), ("A", 26, 50.0), ("B", 2, 0.0)]
        source = spark.sql("""
            SELECT * FROM VALUES
            ('A', 1, 10D), ('A', 1, 20D), ('A', 2, 30D),
            ('A', 25, 40D), ('A', 26, 50D), ('B', 2, 0D)
            AS transactions(nameOrig, step, amount)
        """)
        rows = pipeline.add_prior_features(source).collect()
        assert len(rows) == len(data)
        features = {(r.nameOrig, r.step): r for r in rows}
        assert features["A", 1].prior_24h_count == 0
        assert features["A", 2].prior_24h_count == 2
        assert features["A", 2].prior_24h_amount == 30.0
        assert features["A", 25].prior_24h_count == 3
        assert features["A", 26].prior_24h_count == 2
        assert features["A", 26].prior_all_count == 4
        assert features["B", 2].amount_to_prior_avg is None
    finally:
        spark.stop()

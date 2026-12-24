from pathlib import Path

import pytest
import sqlglot
from sqlglot.optimizer.qualify import qualify

ROOT = Path(__file__).resolve().parents[1]
VIEW_FIELDS = {
    "step": "INT64", "transaction_type": "STRING", "amount": "FLOAT64",
    "origin_id": "STRING", "destination_id": "STRING",
    "origin_balance_before": "FLOAT64", "origin_balance_after": "FLOAT64",
    "destination_balance_before": "FLOAT64", "destination_balance_after": "FLOAT64",
    "fraud_label": "INT64", "simulator_flag": "INT64", "prior_24h_count": "INT64",
    "prior_24h_amount": "FLOAT64", "prior_all_count": "INT64",
    "prior_24h_avg_amount": "FLOAT64", "amount_to_prior_avg": "FLOAT64",
}
SCHEMA = {"test-project": {"risk_analytics": {"transactions": VIEW_FIELDS}}}
QUERIES = [ROOT / "sql/data_quality.sql", ROOT / "sql/transaction_analysis.sql",
           *sorted((ROOT / "sql/analysis").glob("*.sql"))]


@pytest.mark.parametrize("path", QUERIES, ids=lambda path: path.name)
def test_bigquery_query_syntax_and_columns(path):
    sql = path.read_text(encoding="utf-8").replace("__PROJECT__", "test-project")
    statements = sqlglot.parse(sql, read="bigquery")
    assert len(statements) == 1
    qualify(statements[0], dialect="bigquery", schema=SCHEMA,
            validate_qualify_columns=True)


def test_view_ddl_parses():
    sql = (ROOT / "sql/schema.sql").read_text(encoding="utf-8").replace("__PROJECT__", "test-project")
    statement = sqlglot.parse_one(sql, read="bigquery")
    assert statement.key == "create"
    raw = {
        "step": "INT64", "type": "STRING", "amount": "FLOAT64",
        "nameOrig": "STRING", "nameDest": "STRING", "oldbalanceOrg": "FLOAT64",
        "newbalanceOrig": "FLOAT64", "oldbalanceDest": "FLOAT64",
        "newbalanceDest": "FLOAT64", "isFraud": "INT64", "isFlaggedFraud": "INT64",
        "prior_24h_count": "INT64", "prior_24h_amount": "FLOAT64",
        "prior_all_count": "INT64", "prior_24h_avg_amount": "FLOAT64",
        "amount_to_prior_avg": "FLOAT64",
    }
    raw_schema = {"test-project": {"risk_analytics": {"transactions_raw": raw}}}
    qualify(statement.expression, dialect="bigquery", schema=raw_schema,
            validate_qualify_columns=True)

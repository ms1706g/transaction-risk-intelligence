# Data quality report

Source: `PS_20174392719_1491204439457_log.csv`

SHA-256: `16910f90577b0d981bf8ff289714510bb89bc71bff7d3f220f024e287e4eea6b`

## Counts

| Check | Count |
|---|---:|
| destination_balance_mismatches | 628,237 |
| destination_checked | 2,770,409 |
| exact_duplicate_rows | 0 |
| fraud | 8,213 |
| invalid | 0 |
| origin_balance_mismatches | 3,779,503 |
| rows | 6,362,620 |
| valid | 6,362,620 |

## Valid transactions by type

| Type | Transactions | Fraud labels |
|---|---:|---:|
| CASH_IN | 1,399,284 | 0 |
| CASH_OUT | 2,237,500 | 4,116 |
| DEBIT | 41,432 | 0 |
| PAYMENT | 2,151,495 | 0 |
| TRANSFER | 532,909 | 4,097 |

Valid step range 1–743.

## Notes

- Counts by type and fraud refer to structurally valid rows.
- Exact duplicates are counted on parsed raw strings and retained.
- Balance checks are diagnostics with absolute tolerance 0.01; rows are retained.
- Destination check covers TRANSFER and CASH_OUT only.
- Numeric types are validated by parsing; cleaned CSV retains normalized text.

## Empty raw fields

- `step` — 0
- `type` — 0
- `amount` — 0
- `nameOrig` — 0
- `oldbalanceOrg` — 0
- `newbalanceOrig` — 0
- `nameDest` — 0
- `oldbalanceDest` — 0
- `newbalanceDest` — 0
- `isFraud` — 0
- `isFlaggedFraud` — 0

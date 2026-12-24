import pandas as pd
import pytest

from src.validation.profile_data import FIELDS, balance_mismatches, profile, validate_chunk


def row(**changes):
    values = dict(zip(FIELDS, ["1", "TRANSFER", "10", "C1", "20", "10",
                               "C2", "5", "15", "0", "0"]))
    values.update(changes)
    return values


def test_validation_and_balance_checks():
    raw = pd.DataFrame([row(), row(amount="0"), row(amount="-1"), row(amount=""),
                        row(type="UNKNOWN"), row(step="1.5"), row(isFraud="2"),
                        row(amount="inf"), row(nameOrig="")])
    frame, numbers, invalid = validate_chunk(raw)
    assert invalid.tolist() == [False, False, True, True, True, True, True, True, True]
    assert balance_mismatches(frame.iloc[:1], numbers.iloc[:1]) == (0, 1, 0)


def test_profile_duplicates_across_chunks_and_quarantine(tmp_path):
    source = tmp_path / "source.csv"
    pd.DataFrame([row(), row(amount="0"), row(), row(amount="")]).to_csv(source, index=False)
    result = profile(source, tmp_path / "out", tmp_path / "reports", size=2)
    assert result["counts"]["rows"] == 4
    assert result["counts"]["valid"] == 3
    assert result["counts"]["invalid"] == 1
    assert result["counts"]["exact_duplicate_rows"] == 1
    assert result["counts"]["fraud"] == 0
    assert len(pd.read_csv(tmp_path / "out" / "transactions_quarantine.csv")) == 1
    with pytest.raises(FileExistsError):
        profile(source, tmp_path / "out", tmp_path / "reports")


def test_rejects_unexpected_header(tmp_path):
    source = tmp_path / "bad.csv"
    source.write_text("wrong,header\n1,2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Unexpected CSV header"):
        profile(source, tmp_path / "out", tmp_path / "reports")

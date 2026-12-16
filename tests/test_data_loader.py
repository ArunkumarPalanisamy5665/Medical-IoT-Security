"""Tests for src/data_loader.py."""

import pytest

from src.data_loader import load_csv_dataset


def test_load_csv_dataset_drops_identifiers_and_profiles(sample_csv_path):
    df, val = load_csv_dataset(sample_csv_path)
    assert val.is_valid is True
    assert val.row_count_loaded == 180
    assert "SrcMac" in val.dropped_identifier_columns
    assert "SrcMac" not in df.columns
    assert val.infinite_values_total >= 1
    assert val.missing_values_total >= 1
    assert val.binary_distribution == {"Normal": 120, "Malicious": 60}
    assert set(val.category_distribution.keys()) == {"Normal", "DDoS", "MITM"}


def test_load_csv_missing_target_raises(tmp_path):
    bad_csv = tmp_path / "bad.csv"
    bad_csv.write_text("col1,col2\n1,2\n3,4\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_csv_dataset(bad_csv)

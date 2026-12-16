"""Tests for src/preprocessing.py and leakage prevention."""

import numpy as np

from src.data_loader import load_csv_dataset
from src.preprocessing import prepare_ml_datasets, save_preprocessing_bundle, load_preprocessing_bundle


def test_preprocessing_splits_and_handles_nan_inf(sample_csv_path, tmp_path):
    df, val = load_csv_dataset(sample_csv_path)
    prepared = prepare_ml_datasets(df, max_features=6)

    assert (
        prepared.X_train.shape[0]
        + prepared.X_cal.shape[0]
        + prepared.X_val.shape[0]
        + prepared.X_test.shape[0]
        == len(df)
    )
    assert not np.isnan(prepared.X_train).any()
    assert not np.isinf(prepared.X_train).any()
    assert not np.isnan(prepared.X_test).any()
    assert len(prepared.selected_feature_names) <= 6
    assert prepared.train_norm_p99 > 0.0

    bundle_path = save_preprocessing_bundle(
        prepared,
        raw_feature_columns=val.feature_columns,
        numeric_columns=val.numeric_columns,
        categorical_columns=val.categorical_columns,
        output_dir=tmp_path,
    )
    assert bundle_path.exists()
    assert (tmp_path / "heldout_test_manifest.csv").exists()
    loaded = load_preprocessing_bundle(tmp_path)
    assert loaded["selected_feature_names"] == prepared.selected_feature_names
    assert loaded["train_norm_p99"] == prepared.train_norm_p99


def test_ports_excluded_and_chronological_split_used(tmp_path):
    import pandas as pd

    rows = []
    for i in range(40):
        rows.append(
            {
                "Timestamp": f"2024-01-01 00:{i:02d}:00",
                "Src Port": 1000 + i,
                "Dst Port": 80 if i < 20 else 443,
                "Flow Duration": float(100 + i),
                "Packet Length Mean": float(50 + (i % 10)),
                "Label": "Benign" if i < 20 else "DDoS",
            }
        )
    csv_path = tmp_path / "ports_ts.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    df, val = load_csv_dataset(csv_path)
    assert "Src Port" not in val.feature_columns
    assert "Dst Port" not in val.feature_columns
    assert "Src Port" in val.dropped_identifier_columns
    assert "Dst Port" in val.dropped_identifier_columns
    assert "_capture_timestamp" not in val.feature_columns

    prepared = prepare_ml_datasets(df, max_features=4)
    assert prepared.split_strategy == "per_category_chronological_60_10_15_15"
    assert prepared.X_train.shape[0] + prepared.X_cal.shape[0] + prepared.X_val.shape[0] + prepared.X_test.shape[0] == 40
    # Latest timestamps for each category must be in test_manifest_df
    assert set(prepared.test_manifest_df["attack_category"].unique()) == {"Normal", "DDoS"}

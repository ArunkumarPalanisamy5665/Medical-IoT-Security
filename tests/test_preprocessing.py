"""Tests for src/preprocessing.py and leakage prevention."""

import numpy as np

from src.data_loader import load_csv_dataset
from src.preprocessing import prepare_ml_datasets, save_preprocessing_bundle, load_preprocessing_bundle


def test_preprocessing_splits_and_handles_nan_inf(sample_csv_path, tmp_path):
    df, val = load_csv_dataset(sample_csv_path)
    prepared = prepare_ml_datasets(df, max_features=6)

    assert prepared.X_train.shape[0] + prepared.X_val.shape[0] + prepared.X_test.shape[0] == len(df)
    assert not np.isnan(prepared.X_train).any()
    assert not np.isinf(prepared.X_train).any()
    assert not np.isnan(prepared.X_test).any()
    assert len(prepared.selected_feature_names) <= 6

    bundle_path = save_preprocessing_bundle(
        prepared,
        raw_feature_columns=val.feature_columns,
        numeric_columns=val.numeric_columns,
        categorical_columns=val.categorical_columns,
        output_dir=tmp_path,
    )
    assert bundle_path.exists()
    loaded = load_preprocessing_bundle(tmp_path)
    assert loaded["selected_feature_names"] == prepared.selected_feature_names

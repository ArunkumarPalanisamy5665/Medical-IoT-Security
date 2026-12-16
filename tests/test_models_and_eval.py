"""Tests for src/model_training.py and src/model_evaluation.py."""

from sklearn.calibration import CalibratedClassifierCV
from sklearn.frozen import FrozenEstimator

from src.data_loader import load_csv_dataset
from src.model_training import load_trained_model, train_and_evaluate_all
from src.preprocessing import prepare_ml_datasets


def test_train_and_evaluate_all_models(sample_csv_path, tmp_path):
    df, _ = load_csv_dataset(sample_csv_path)
    prepared = prepare_ml_datasets(df, max_features=6)

    summary = train_and_evaluate_all(
        prepared=prepared,
        model_names=["Logistic Regression", "Decision Tree", "Random Forest", "XGBoost"],
        calibrate_probabilities=False,
        models_dir=tmp_path,
    )

    assert summary["best_binary_model"] in summary["binary_metrics"]
    assert summary["best_multiclass_model"] in summary["multiclass_metrics"]
    for m_name, splits in summary["binary_metrics"].items():
        test_m = splits["test"]
        assert 0.0 <= test_m["accuracy"] <= 1.0
        assert 0.0 <= test_m["f1_macro"] <= 1.0
        assert 0.0 <= test_m["fpr"] <= 1.0
        assert 0.0 <= test_m["fnr"] <= 1.0


def test_calibration_uses_frozen_estimator_and_separate_cal_split(tmp_path):
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(42)
    rows = []
    for cat, lbl in [("Normal", "Benign"), ("DDoS", "DDoS"), ("Recon", "Recon")]:
        offset = {"Normal": 0.0, "DDoS": 5.0, "Recon": -5.0}[cat]
        for i in range(60):
            rows.append(
                {
                    "Flow Duration": float(100 + offset * 20 + rng.normal(0, 2)),
                    "Packet Length Mean": float(50 + offset * 10 + rng.normal(0, 1)),
                    "Flow Bytes/s": float(1000 + offset * 50 + rng.normal(0, 5)),
                    "Label": lbl,
                }
            )
    csv_path = tmp_path / "cal_test.csv"
    pd.DataFrame(rows).to_csv(csv_path, index=False)

    df, _ = load_csv_dataset(csv_path)
    prepared = prepare_ml_datasets(df, max_features=3)
    assert prepared.X_cal.shape[0] >= 15

    summary = train_and_evaluate_all(
        prepared=prepared,
        model_names=["Logistic Regression", "XGBoost"],
        calibrate_probabilities=True,
        models_dir=tmp_path,
    )
    assert summary["calibration_verified"]["binary"]["Logistic Regression"] is True
    assert summary["calibration_verified"]["binary"]["XGBoost"] is True
    assert summary["calibration_verified"]["multiclass"]["Logistic Regression"] is True
    assert summary["calibration_verified"]["multiclass"]["XGBoost"] is True

    served = load_trained_model("binary", "XGBoost", raw=False, models_dir=tmp_path)
    assert isinstance(served, CalibratedClassifierCV)
    assert isinstance(served.estimator, FrozenEstimator)

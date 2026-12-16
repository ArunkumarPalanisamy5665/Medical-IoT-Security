"""Tests for src/model_training.py and src/model_evaluation.py."""

from src.data_loader import load_csv_dataset
from src.model_training import train_and_evaluate_all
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

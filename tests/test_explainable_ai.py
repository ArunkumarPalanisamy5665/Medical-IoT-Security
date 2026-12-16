"""Tests for src/explainable_ai.py."""

from src.data_loader import load_csv_dataset
from src.explainable_ai import compute_global_shap_summary, explain_single_record
from src.model_training import load_trained_model, train_and_evaluate_all
from src.preprocessing import prepare_ml_datasets


def test_shap_global_and_single_record(sample_csv_path, tmp_path):
    df, _ = load_csv_dataset(sample_csv_path)
    prepared = prepare_ml_datasets(df, max_features=6)
    summary = train_and_evaluate_all(
        prepared=prepared,
        model_names=["Random Forest"],
        calibrate_probabilities=False,
        models_dir=tmp_path,
    )
    raw_model = load_trained_model("binary", summary["best_binary_model"], raw=True, models_dir=tmp_path)

    global_shap = compute_global_shap_summary(
        raw_model=raw_model,
        X_sample=prepared.X_test,
        feature_names=prepared.selected_feature_names,
        max_bg=20,
        max_explain=20,
    )
    assert len(global_shap["feature_importance"]) == len(prepared.selected_feature_names)

    local_shap = explain_single_record(
        raw_model=raw_model,
        X_background=prepared.X_test,
        X_record=prepared.X_test[0],
        feature_names=prepared.selected_feature_names,
    )
    assert len(local_shap["top_factors"]) > 0
    assert isinstance(local_shap["narrative"], str)

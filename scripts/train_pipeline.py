"""End-to-end CLI pipeline: load dataset -> preprocess -> train & evaluate -> SHAP summary."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from config.settings import DATASETS_RAW_DIR, MODELS_DIR
from src.data_loader import discover_available_datasets, load_csv_dataset, save_dataset_profile
from src.explainable_ai import compute_global_shap_summary, save_shap_summary
from src.model_training import load_trained_model, train_and_evaluate_all
from src.preprocessing import prepare_ml_datasets, save_preprocessing_bundle


def run_pipeline(dataset_path: Path | None = None) -> None:
    if dataset_path is None:
        available = discover_available_datasets(DATASETS_RAW_DIR)
        if not available:
            raise FileNotFoundError(
                f"No CSV datasets found in {DATASETS_RAW_DIR}. Run scripts/download_dataset.py first."
            )
        dataset_path = available[0]

    print(f"[1/5] Loading dataset: {dataset_path.name}")
    df, validation = load_csv_dataset(dataset_path)
    save_dataset_profile(validation, MODELS_DIR)
    print(
        f"      Schema={validation.schema_type} | Rows={validation.row_count_loaded:,} | "
        f"Features={len(validation.feature_columns)} | Distribution={validation.category_distribution}"
    )

    print("[2/5] Running leakage-free preprocessing & feature selection...")
    prepared = prepare_ml_datasets(df)
    save_preprocessing_bundle(
        prepared=prepared,
        raw_feature_columns=validation.feature_columns,
        numeric_columns=validation.numeric_columns,
        categorical_columns=validation.categorical_columns,
        output_dir=MODELS_DIR,
    )
    print(
        f"      Split Train/Val/Test = {prepared.summary.train_rows}/{prepared.summary.val_rows}/"
        f"{prepared.summary.test_rows} | Selected Features = {len(prepared.selected_feature_names)}"
    )

    print("[3/5] Training & evaluating models (Logistic Regression, Decision Tree, Random Forest, XGBoost)...")
    summary = train_and_evaluate_all(
        prepared=prepared,
        models_dir=MODELS_DIR,
        progress_callback=lambda msg, pct: print(f"      [{pct*100:4.0f}%] {msg}"),
    )
    print(f"      Best Binary Model: {summary['best_binary_model']}")
    print(f"      Best Multiclass Model: {summary['best_multiclass_model']}")

    print("[4/5] Computing global SHAP feature importance...")
    best_raw = load_trained_model("binary", summary["best_binary_model"], raw=True, models_dir=MODELS_DIR)
    shap_summary = compute_global_shap_summary(
        raw_model=best_raw,
        X_sample=prepared.X_test,
        feature_names=prepared.selected_feature_names,
    )
    save_shap_summary(shap_summary, MODELS_DIR)
    top3 = [(x["feature"], x["mean_abs_shap"]) for x in shap_summary["feature_importance"][:3]]
    print(f"      Top 3 SHAP features: {top3}")

    print("[5/5] Pipeline complete. Artifacts saved to models/")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train Medical IoT Security ML Pipeline")
    parser.add_argument("--dataset", type=str, default=None, help="Path to CSV dataset")
    args = parser.parse_args()
    run_pipeline(Path(args.dataset) if args.dataset else None)

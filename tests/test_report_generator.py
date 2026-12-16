"""Tests for src/report_generator.py."""

from src.data_loader import load_csv_dataset
from src.model_training import train_and_evaluate_all
from src.preprocessing import prepare_ml_datasets
from src.report_generator import export_csv_report, export_pdf_report


def test_export_csv_and_pdf_reports(sample_csv_path, tmp_path):
    df, val = load_csv_dataset(sample_csv_path)
    prepared = prepare_ml_datasets(df, max_features=6)
    summary = train_and_evaluate_all(
        prepared=prepared,
        model_names=["Decision Tree"],
        calibrate_probabilities=False,
        models_dir=tmp_path,
    )

    csv_path = export_csv_report(summary, output_dir=tmp_path)
    assert csv_path.exists()
    assert csv_path.stat().st_size > 50

    pdf_path = export_pdf_report(
        dataset_profile=val.to_dict(),
        eval_summary=summary,
        shap_summary={"feature_importance": [{"feature": "Rate", "mean_abs_shap": 0.12}]},
        output_dir=tmp_path,
    )
    assert pdf_path.exists()
    assert pdf_path.stat().st_size > 500

"""Tests for src/prediction.py and src/risk_assessment.py."""

from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import pytest

from src.data_loader import load_csv_dataset
from src.model_training import train_and_evaluate_all
from src.prediction import clear_inference_cache, get_cached_model, predict_records
from src.preprocessing import prepare_ml_datasets, save_preprocessing_bundle
from src.risk_assessment import compute_risk_assessment


def test_risk_assessment_bounds_and_tiers():
    norm = compute_risk_assessment(is_malicious=False, attack_category="Normal", model_confidence=0.95)
    assert 0 <= norm.risk_score <= 20
    assert norm.risk_level == "Low"

    crit = compute_risk_assessment(is_malicious=True, attack_category="DDoS", model_confidence=0.96, anomaly_context_score=0.9)
    assert crit.risk_score >= 75
    assert crit.risk_level == "Critical"
    assert len(crit.recommendations) >= 1


def test_predict_records_handles_unseen_category_and_missing_cols(sample_csv_path, tmp_path):
    df, val = load_csv_dataset(sample_csv_path)
    prepared = prepare_ml_datasets(df, max_features=6)
    save_preprocessing_bundle(
        prepared,
        raw_feature_columns=val.feature_columns,
        numeric_columns=val.numeric_columns,
        categorical_columns=val.categorical_columns,
        output_dir=tmp_path,
    )
    train_and_evaluate_all(
        prepared=prepared,
        model_names=["Decision Tree", "Random Forest"],
        calibrate_probabilities=False,
        models_dir=tmp_path,
    )

    unseen = pd.DataFrame(
        [
            {"Dur": 5.0, "SrcBytes": 12000, "DstBytes": 10, "Rate": 1500, "Proto": "unseen_proto"},
            {"Dur": 0.2, "SrcBytes": 200, "DstBytes": 300, "Rate": 20, "Proto": "tcp"},
        ]
    )
    preds, warnings_list = predict_records(
        unseen,
        binary_model_name="Random Forest",
        multiclass_model_name="Random Forest",
        models_dir=tmp_path,
    )
    assert len(preds) == 2
    assert set(preds["Prediction"]).issubset({"Normal", "Malicious"})
    assert (preds["Risk_Score"] >= 0).all() and (preds["Risk_Score"] <= 100).all()
    assert len(warnings_list) >= 1  # missing Temp/SpO2 warning

    with pytest.raises(ValueError):
        predict_records(pd.DataFrame([{"completely_wrong": 1}]), models_dir=tmp_path)


def test_cached_vs_uncached_predictions_and_thread_safety(sample_csv_path, tmp_path):
    df, val = load_csv_dataset(sample_csv_path)
    prepared = prepare_ml_datasets(df, max_features=6)
    save_preprocessing_bundle(
        prepared,
        raw_feature_columns=val.feature_columns,
        numeric_columns=val.numeric_columns,
        categorical_columns=val.categorical_columns,
        output_dir=tmp_path,
    )
    train_and_evaluate_all(
        prepared=prepared,
        model_names=["Decision Tree", "Random Forest"],
        calibrate_probabilities=False,
        models_dir=tmp_path,
    )

    sample_inputs = df.drop(columns=["binary_label", "attack_category"]).head(10).copy()
    clear_inference_cache(tmp_path)

    res_uncached, w_uncached = predict_records(
        sample_inputs,
        binary_model_name="Random Forest",
        multiclass_model_name="Random Forest",
        models_dir=tmp_path,
        use_cache=False,
    )
    res_cached_1, w_cached_1 = predict_records(
        sample_inputs,
        binary_model_name="Random Forest",
        multiclass_model_name="Random Forest",
        models_dir=tmp_path,
        use_cache=True,
    )
    res_cached_2, _ = predict_records(
        sample_inputs,
        binary_model_name="Random Forest",
        multiclass_model_name="Random Forest",
        models_dir=tmp_path,
        use_cache=True,
    )

    pd.testing.assert_frame_equal(res_uncached, res_cached_1)
    pd.testing.assert_frame_equal(res_cached_1, res_cached_2)
    assert w_uncached == w_cached_1

    # Verify same in-memory object is reused until invalidated
    m_before = get_cached_model("binary", "Random Forest", models_dir=tmp_path)
    m_same = get_cached_model("binary", "Random Forest", models_dir=tmp_path)
    assert m_before is m_same

    clear_inference_cache(tmp_path)
    m_after = get_cached_model("binary", "Random Forest", models_dir=tmp_path)
    assert m_after is not m_before

    # Thread-safe concurrent inference
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [
            pool.submit(
                predict_records,
                sample_inputs.iloc[[i % len(sample_inputs)]],
                "Random Forest",
                "Random Forest",
                tmp_path,
                True,
            )
            for i in range(12)
        ]
        for fut in futures:
            out_df, _ = fut.result()
            assert len(out_df) == 1


def test_single_record_risk_score_matches_different_batches(sample_csv_path, tmp_path):
    """Req 4: Same record must receive identical Risk_Score alone and inside different batches."""
    df, val = load_csv_dataset(sample_csv_path)
    prepared = prepare_ml_datasets(df, max_features=6)
    save_preprocessing_bundle(
        prepared,
        raw_feature_columns=val.feature_columns,
        numeric_columns=val.numeric_columns,
        categorical_columns=val.categorical_columns,
        output_dir=tmp_path,
    )
    train_and_evaluate_all(
        prepared=prepared,
        model_names=["Decision Tree", "Random Forest"],
        calibrate_probabilities=False,
        models_dir=tmp_path,
    )

    features = df.drop(columns=["binary_label", "attack_category"]).copy()
    target_row = features.iloc[[0]]
    batch_a = features.iloc[:5]
    batch_b = pd.concat([features.iloc[[0]], features.iloc[10:25]], ignore_index=True)

    res_single, _ = predict_records(target_row, "Random Forest", "Random Forest", models_dir=tmp_path)
    res_a, _ = predict_records(batch_a, "Random Forest", "Random Forest", models_dir=tmp_path)
    res_b, _ = predict_records(batch_b, "Random Forest", "Random Forest", models_dir=tmp_path)

    assert res_single.iloc[0]["Risk_Score"] == res_a.iloc[0]["Risk_Score"]
    assert res_single.iloc[0]["Risk_Score"] == res_b.iloc[0]["Risk_Score"]
    assert res_single.iloc[0]["Risk_Level"] == res_a.iloc[0]["Risk_Level"]
    assert res_single.iloc[0]["Risk_Level"] == res_b.iloc[0]["Risk_Level"]

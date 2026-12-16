"""Tests for src/replay_engine.py (Phase 2 — P1 Recorded Dataset Replay)."""

from __future__ import annotations

import pandas as pd

from src.data_loader import load_csv_dataset
from src.model_training import train_and_evaluate_all
from src.preprocessing import prepare_ml_datasets, save_preprocessing_bundle
from src.replay_engine import (
    REPLAY_SCENARIOS,
    ReplaySessionState,
    build_heldout_replay_pool,
    filter_replay_scenario,
    pause_replay,
    reset_replay,
    resume_replay,
    start_replay,
    step_replay,
    stop_replay,
)


def test_replay_state_transitions_and_step_inference(sample_csv_path, tmp_path):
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

    pool = build_heldout_replay_pool(df)
    assert len(pool) == prepared.summary.test_rows
    assert "_actual_binary" in pool.columns
    assert "_actual_category" in pool.columns

    stream = filter_replay_scenario(pool, scenario="Mixed Held-Out Stream", max_records=6)
    assert len(stream) > 0

    state = ReplaySessionState(batch_size=2)
    start_replay(state, total_records=len(stream), scenario="Mixed Held-Out Stream")
    assert state.status == "running"

    processed = step_replay(
        state,
        stream,
        binary_model_name="Random Forest",
        multiclass_model_name="Random Forest",
        models_dir=tmp_path,
    )
    assert processed == min(2, len(stream))
    assert state.replayed_count == processed
    assert state.correct_binary + state.incorrect_binary == processed
    assert state.correct_category + state.incorrect_category == processed

    # Verify ground-truth labels were stripped from model input rows
    for row_dict in state.input_rows:
        assert "binary_label" not in row_dict
        assert "attack_category" not in row_dict
        assert "_actual_binary" not in row_dict
        assert "_actual_category" not in row_dict

    pause_replay(state)
    assert state.status == "paused"
    assert step_replay(state, stream, models_dir=tmp_path) == 0

    resume_replay(state)
    assert state.status == "running"

    stop_replay(state)
    assert state.status == "stopped"

    reset_replay(state, total_records=len(stream))
    assert state.status == "idle"
    assert state.replayed_count == 0
    assert state.cursor == 0


def test_replay_all_ciciomt_scenarios_supported():
    assert set(REPLAY_SCENARIOS) == {
        "Mixed Held-Out Stream",
        "Normal",
        "Recon",
        "DoS",
        "DDoS",
        "MQTT",
        "Spoofing",
    }
    synthetic_pool = pd.DataFrame(
        [
            {"Dur": 1.0, "_actual_binary": "Normal", "_actual_category": "Normal"},
            {"Dur": 2.0, "_actual_binary": "Malicious", "_actual_category": "Recon"},
            {"Dur": 3.0, "_actual_binary": "Malicious", "_actual_category": "DoS"},
            {"Dur": 4.0, "_actual_binary": "Malicious", "_actual_category": "DDoS"},
            {"Dur": 5.0, "_actual_binary": "Malicious", "_actual_category": "MQTT"},
            {"Dur": 6.0, "_actual_binary": "Malicious", "_actual_category": "Spoofing"},
        ]
    )
    for sc in ["Normal", "Recon", "DoS", "DDoS", "MQTT", "Spoofing"]:
        sub = filter_replay_scenario(synthetic_pool, scenario=sc, max_records=10)
        assert len(sub) == 1
        assert sub.iloc[0]["_actual_category"] == sc

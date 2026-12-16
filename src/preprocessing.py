"""Leakage-free preprocessing pipeline, train/val/test splitting, and persistence."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, LabelEncoder, OrdinalEncoder, RobustScaler, StandardScaler

from config.settings import (
    MODELS_DIR,
    PREPROCESSOR_FILENAME,
    RANDOM_STATE,
    TEST_RATIO,
    TRAIN_RATIO,
    VAL_RATIO,
)
from src.feature_selection import FeatureSelectionReport, select_features_on_train


@dataclass
class PreprocessingSummary:
    total_rows_before_dedup: int
    total_rows_after_dedup: int
    duplicates_removed: int
    train_rows: int
    cal_rows: int
    val_rows: int
    test_rows: int
    numeric_features: int
    categorical_features: int
    selected_features: List[str]
    class_names_multiclass: List[str]
    imbalance_strategy: str
    split_strategy: str = "per_category_chronological_60_10_15_15"
    train_norm_p99: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PreparedDatasets:
    X_train: np.ndarray
    X_cal: np.ndarray
    X_val: np.ndarray
    X_test: np.ndarray
    y_train_bin: np.ndarray
    y_cal_bin: np.ndarray
    y_val_bin: np.ndarray
    y_test_bin: np.ndarray
    y_train_multi: np.ndarray
    y_cal_multi: np.ndarray
    y_val_multi: np.ndarray
    y_test_multi: np.ndarray
    selected_feature_names: List[str]
    all_transformed_feature_names: List[str]
    label_encoder: LabelEncoder
    preprocessor: ColumnTransformer
    summary: PreprocessingSummary
    feature_selection_report: FeatureSelectionReport
    train_norm_p99: float = 1.0
    split_strategy: str = "per_category_chronological_60_10_15_15"
    test_manifest_df: Optional[pd.DataFrame] = None


def _clean_infinities(df: pd.DataFrame, numeric_cols: List[str]) -> pd.DataFrame:
    cleaned = df.copy()
    for col in numeric_cols:
        vals = pd.to_numeric(cleaned[col], errors="coerce")
        vals = vals.replace([np.inf, -np.inf], np.nan)
        cleaned[col] = vals.astype(np.float32)
    return cleaned


def _safe_stratify(y: pd.Series) -> Optional[pd.Series]:
    counts = y.value_counts()
    if len(counts) < 2 or counts.min() < 3:
        return None
    return y


def prepare_ml_datasets(
    df: pd.DataFrame,
    remove_duplicates: bool = True,
    max_features: int = 40,
    random_state: int = RANDOM_STATE,
) -> PreparedDatasets:
    """
    Split data into train/val/test BEFORE fitting any imputation, scaling, encoding,
    or feature selection to strictly prevent data leakage.
    """
    work_df = df.copy()
    has_ts = "_capture_timestamp" in work_df.columns
    ts_series = work_df.pop("_capture_timestamp") if has_ts else None
    rows_before = len(work_df)

    if remove_duplicates:
        dedup_mask = ~work_df.duplicated()
        work_df = work_df.loc[dedup_mask].reset_index(drop=True)
        if ts_series is not None:
            ts_series = ts_series.loc[dedup_mask].reset_index(drop=True)
    rows_after = len(work_df)
    dups_removed = rows_before - rows_after

    target_cols = ["binary_label", "attack_category"]
    feature_cols = [c for c in work_df.columns if c not in target_cols]

    numeric_cols = [c for c in feature_cols if pd.api.types.is_numeric_dtype(work_df[c])]
    categorical_cols = [c for c in feature_cols if c not in numeric_cols]

    X_raw = _clean_infinities(work_df[feature_cols], numeric_cols)
    y_bin = work_df["binary_label"].to_numpy(dtype=np.int64)

    # Encode multiclass attack categories
    le = LabelEncoder()
    y_multi = le.fit_transform(work_df["attack_category"].astype(str))

    # Split 60% Train / 10% Calibration / 15% Validation / 15% Test
    # Use per-category chronological splitting when capture timestamps are available
    # so every attack class is represented in all splits without temporal interleaving.
    if ts_series is not None and ts_series.notna().all():
        split_strategy = "per_category_chronological_60_10_15_15"
        train_idx, cal_idx, val_idx, test_idx = [], [], [], []
        for cat_val in np.unique(y_multi):
            cat_positions = np.where(y_multi == cat_val)[0]
            cat_ts = ts_series.iloc[cat_positions].to_numpy()
            order = np.argsort(cat_ts, kind="mergesort")
            ordered_pos = cat_positions[order]
            n_cat = len(ordered_pos)
            n_train = max(1, int(round(0.60 * n_cat)))
            n_cal = max(1, int(round(0.10 * n_cat)))
            n_val = max(1, int(round(0.15 * n_cat)))
            while n_train + n_cal + n_val >= n_cat and n_train > 1:
                n_train -= 1
            train_idx.extend(ordered_pos[:n_train].tolist())
            cal_idx.extend(ordered_pos[n_train : n_train + n_cal].tolist())
            val_idx.extend(ordered_pos[n_train + n_cal : n_train + n_cal + n_val].tolist())
            test_idx.extend(ordered_pos[n_train + n_cal + n_val :].tolist())
        train_idx = np.array(sorted(train_idx), dtype=np.int64)
        cal_idx = np.array(sorted(cal_idx), dtype=np.int64)
        val_idx = np.array(sorted(val_idx), dtype=np.int64)
        test_idx = np.array(sorted(test_idx), dtype=np.int64)
    else:
        split_strategy = "stratified_random_60_10_15_15_no_timestamp"
        all_idx = np.arange(len(X_raw), dtype=np.int64)
        strat_all = _safe_stratify(pd.Series(y_multi))
        train_idx, temp_idx = train_test_split(
            all_idx,
            test_size=0.40,
            random_state=random_state,
            stratify=strat_all,
        )
        strat_temp = _safe_stratify(pd.Series(y_multi[temp_idx]))
        cal_idx, val_test_idx = train_test_split(
            temp_idx,
            test_size=0.75,  # 0.75 * 0.40 = 0.30 (15% val + 15% test)
            random_state=random_state,
            stratify=strat_temp,
        )
        strat_vt = _safe_stratify(pd.Series(y_multi[val_test_idx]))
        val_idx, test_idx = train_test_split(
            val_test_idx,
            test_size=0.50,
            random_state=random_state,
            stratify=strat_vt,
        )

    X_train_raw = X_raw.iloc[train_idx].reset_index(drop=True)
    X_cal_raw = X_raw.iloc[cal_idx].reset_index(drop=True)
    X_val_raw = X_raw.iloc[val_idx].reset_index(drop=True)
    X_test_raw = X_raw.iloc[test_idx].reset_index(drop=True)
    yb_train, yb_cal, yb_val, yb_test = y_bin[train_idx], y_bin[cal_idx], y_bin[val_idx], y_bin[test_idx]
    ym_train, ym_cal, ym_val, ym_test = y_multi[train_idx], y_multi[cal_idx], y_multi[val_idx], y_multi[test_idx]
    test_manifest_df = work_df.iloc[test_idx].reset_index(drop=True)

    # Build leakage-free ColumnTransformer fitted ONLY on X_train_raw
    transformers = []
    if numeric_cols:
        num_pipe = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("robust", RobustScaler()),
                ("arcsinh", FunctionTransformer(np.arcsinh, validate=False)),
                ("scaler", StandardScaler()),
            ]
        )
        transformers.append(("num", num_pipe, numeric_cols))

    if categorical_cols:
        cat_pipe = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="most_frequent")),
                (
                    "encoder",
                    OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1),
                ),
            ]
        )
        transformers.append(("cat", cat_pipe, categorical_cols))

    preprocessor = ColumnTransformer(transformers=transformers, remainder="drop")
    X_train_trans = preprocessor.fit_transform(X_train_raw).astype(np.float32)
    X_cal_trans = preprocessor.transform(X_cal_raw).astype(np.float32)
    X_val_trans = preprocessor.transform(X_val_raw).astype(np.float32)
    X_test_trans = preprocessor.transform(X_test_raw).astype(np.float32)

    all_trans_names = numeric_cols + categorical_cols

    # Feature selection strictly on training split
    selected_names, fs_report = select_features_on_train(
        X_train=X_train_trans,
        y_train=yb_train,
        feature_names=all_trans_names,
        max_features=max_features,
        random_state=random_state,
    )

    selected_indices = [all_trans_names.index(name) for name in selected_names]
    X_train_sel = X_train_trans[:, selected_indices]
    X_cal_sel = X_cal_trans[:, selected_indices]
    X_val_sel = X_val_trans[:, selected_indices]
    X_test_sel = X_test_trans[:, selected_indices]

    # Compute 99th percentile anomaly norm exclusively on training observations
    train_norms = np.linalg.norm(X_train_sel, axis=1)
    train_norm_p99 = float(np.percentile(train_norms, 99)) if len(train_norms) > 0 else 1.0
    train_norm_p99 = max(train_norm_p99, 1e-6)

    summary = PreprocessingSummary(
        total_rows_before_dedup=rows_before,
        total_rows_after_dedup=rows_after,
        duplicates_removed=dups_removed,
        train_rows=len(X_train_sel),
        cal_rows=len(X_cal_sel),
        val_rows=len(X_val_sel),
        test_rows=len(X_test_sel),
        numeric_features=len(numeric_cols),
        categorical_features=len(categorical_cols),
        selected_features=selected_names,
        class_names_multiclass=[str(c) for c in le.classes_],
        imbalance_strategy="class_weight='balanced' / scale_pos_weight & compute_sample_weight (training fold only)",
        split_strategy=split_strategy,
        train_norm_p99=round(train_norm_p99, 6),
    )

    return PreparedDatasets(
        X_train=X_train_sel,
        X_cal=X_cal_sel,
        X_val=X_val_sel,
        X_test=X_test_sel,
        y_train_bin=yb_train,
        y_cal_bin=yb_cal,
        y_val_bin=yb_val,
        y_test_bin=yb_test,
        y_train_multi=ym_train,
        y_cal_multi=ym_cal,
        y_val_multi=ym_val,
        y_test_multi=ym_test,
        selected_feature_names=selected_names,
        all_transformed_feature_names=all_trans_names,
        label_encoder=le,
        preprocessor=preprocessor,
        summary=summary,
        feature_selection_report=fs_report,
        train_norm_p99=train_norm_p99,
        split_strategy=split_strategy,
        test_manifest_df=test_manifest_df,
    )


def save_preprocessing_bundle(
    prepared: PreparedDatasets,
    raw_feature_columns: List[str],
    numeric_columns: List[str],
    categorical_columns: List[str],
    output_dir: Path = MODELS_DIR,
) -> Path:
    """Persist preprocessor, selected feature indices, and schema metadata."""
    output_dir.mkdir(parents=True, exist_ok=True)
    bundle = {
        "preprocessor": prepared.preprocessor,
        "label_encoder": prepared.label_encoder,
        "selected_feature_names": prepared.selected_feature_names,
        "all_transformed_feature_names": prepared.all_transformed_feature_names,
        "selected_indices": [
            prepared.all_transformed_feature_names.index(f)
            for f in prepared.selected_feature_names
        ],
        "raw_feature_columns": raw_feature_columns,
        "numeric_columns": numeric_columns,
        "categorical_columns": categorical_columns,
        "summary": prepared.summary.to_dict(),
        "feature_selection_report": prepared.feature_selection_report.to_dict(),
        "train_norm_p99": prepared.train_norm_p99,
        "split_strategy": prepared.split_strategy,
    }
    out_path = output_dir / PREPROCESSOR_FILENAME
    joblib.dump(bundle, out_path, compress=3)
    if prepared.test_manifest_df is not None:
        manifest_path = output_dir / "heldout_test_manifest.csv"
        prepared.test_manifest_df.to_csv(manifest_path, index=False)
    from src.prediction import clear_inference_cache

    clear_inference_cache(output_dir)
    return out_path


def load_preprocessing_bundle(models_dir: Path = MODELS_DIR) -> Dict[str, Any]:
    """Load persisted preprocessing bundle."""
    path = models_dir / PREPROCESSOR_FILENAME
    if not path.exists():
        raise FileNotFoundError(f"Preprocessing bundle not found at {path}")
    return joblib.load(path)

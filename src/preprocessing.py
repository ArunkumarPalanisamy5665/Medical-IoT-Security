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
from sklearn.preprocessing import LabelEncoder, OrdinalEncoder, RobustScaler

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
    val_rows: int
    test_rows: int
    numeric_features: int
    categorical_features: int
    selected_features: List[str]
    class_names_multiclass: List[str]
    imbalance_strategy: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PreparedDatasets:
    X_train: np.ndarray
    X_val: np.ndarray
    X_test: np.ndarray
    y_train_bin: np.ndarray
    y_val_bin: np.ndarray
    y_test_bin: np.ndarray
    y_train_multi: np.ndarray
    y_val_multi: np.ndarray
    y_test_multi: np.ndarray
    selected_feature_names: List[str]
    all_transformed_feature_names: List[str]
    label_encoder: LabelEncoder
    preprocessor: ColumnTransformer
    summary: PreprocessingSummary
    feature_selection_report: FeatureSelectionReport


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
    rows_before = len(work_df)

    if remove_duplicates:
        work_df = work_df.drop_duplicates().reset_index(drop=True)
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

    # First split: Train vs Temp (Val + Test)
    temp_ratio = VAL_RATIO + TEST_RATIO
    strat_all = _safe_stratify(pd.Series(y_multi))
    X_train_raw, X_temp_raw, yb_train, yb_temp, ym_train, ym_temp = train_test_split(
        X_raw,
        y_bin,
        y_multi,
        test_size=temp_ratio,
        random_state=random_state,
        stratify=strat_all,
    )

    # Second split: Val vs Test (50/50 of temp_ratio)
    val_share = TEST_RATIO / temp_ratio
    strat_temp = _safe_stratify(pd.Series(ym_temp))
    X_val_raw, X_test_raw, yb_val, yb_test, ym_val, ym_test = train_test_split(
        X_temp_raw,
        yb_temp,
        ym_temp,
        test_size=val_share,
        random_state=random_state,
        stratify=strat_temp,
    )

    # Build leakage-free ColumnTransformer fitted ONLY on X_train_raw
    transformers = []
    if numeric_cols:
        num_pipe = Pipeline(
            steps=[
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", RobustScaler()),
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
    X_val_sel = X_val_trans[:, selected_indices]
    X_test_sel = X_test_trans[:, selected_indices]

    summary = PreprocessingSummary(
        total_rows_before_dedup=rows_before,
        total_rows_after_dedup=rows_after,
        duplicates_removed=dups_removed,
        train_rows=len(X_train_sel),
        val_rows=len(X_val_sel),
        test_rows=len(X_test_sel),
        numeric_features=len(numeric_cols),
        categorical_features=len(categorical_cols),
        selected_features=selected_names,
        class_names_multiclass=[str(c) for c in le.classes_],
        imbalance_strategy="class_weight='balanced' / scale_pos_weight (training fold only)",
    )

    return PreparedDatasets(
        X_train=X_train_sel,
        X_val=X_val_sel,
        X_test=X_test_sel,
        y_train_bin=yb_train,
        y_val_bin=yb_val,
        y_test_bin=yb_test,
        y_train_multi=ym_train,
        y_val_multi=ym_val,
        y_test_multi=ym_test,
        selected_feature_names=selected_names,
        all_transformed_feature_names=all_trans_names,
        label_encoder=le,
        preprocessor=preprocessor,
        summary=summary,
        feature_selection_report=fs_report,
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
    }
    out_path = output_dir / PREPROCESSOR_FILENAME
    joblib.dump(bundle, out_path, compress=3)
    from src.prediction import clear_inference_cache

    clear_inference_cache(output_dir)
    return out_path


def load_preprocessing_bundle(models_dir: Path = MODELS_DIR) -> Dict[str, Any]:
    """Load persisted preprocessing bundle."""
    path = models_dir / PREPROCESSOR_FILENAME
    if not path.exists():
        raise FileNotFoundError(f"Preprocessing bundle not found at {path}")
    return joblib.load(path)

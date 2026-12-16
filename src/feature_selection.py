"""Leakage-free feature selection utilities fitted strictly on training data."""

from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import VarianceThreshold

from config.settings import RANDOM_STATE


@dataclass
class FeatureSelectionReport:
    initial_feature_count: int
    selected_feature_count: int
    dropped_zero_variance: List[str]
    dropped_high_correlation: List[str]
    selected_features: List[str]
    top_importances: Dict[str, float]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def select_features_on_train(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    feature_names: List[str],
    corr_threshold: float = 0.98,
    max_features: int = 40,
    random_state: int = RANDOM_STATE,
) -> tuple[List[str], FeatureSelectionReport]:
    """
    Perform variance filtering, collinearity pruning, and tree-based importance ranking
    strictly on the training split to prevent data leakage.
    """
    df_train = pd.DataFrame(X_train, columns=feature_names)
    initial_count = df_train.shape[1]

    # 1. Remove zero/near-zero variance features
    vt = VarianceThreshold(threshold=1e-6)
    vt.fit(df_train)
    keep_mask = vt.get_support()
    dropped_var = [f for f, k in zip(feature_names, keep_mask) if not k]
    kept_after_var = [f for f, k in zip(feature_names, keep_mask) if k]

    if not kept_after_var:
        kept_after_var = list(feature_names)
        dropped_var = []

    df_var = df_train[kept_after_var]

    # 2. Prune redundant highly correlated features
    dropped_corr: List[str] = []
    if df_var.shape[1] > 1:
        corr_matrix = df_var.corr().abs()
        upper = corr_matrix.where(np.triu(np.ones(corr_matrix.shape), k=1).astype(bool))
        dropped_corr = [col for col in upper.columns if any(upper[col] > corr_threshold)]

    kept_after_corr = [f for f in kept_after_var if f not in dropped_corr]
    if not kept_after_corr:
        kept_after_corr = kept_after_var
        dropped_corr = []

    df_clean = df_var[kept_after_corr]

    # 3. Rank features using a fast, bounded Random Forest on a subsample if large
    sample_size = min(len(df_clean), 25_000)
    if len(df_clean) > sample_size:
        rng = np.random.default_rng(random_state)
        idx = rng.choice(len(df_clean), size=sample_size, replace=False)
        X_rank = df_clean.iloc[idx]
        y_rank = y_train[idx]
    else:
        X_rank = df_clean
        y_rank = y_train

    rf_ranker = RandomForestClassifier(
        n_estimators=40,
        max_depth=12,
        n_jobs=-1,
        random_state=random_state,
        class_weight="balanced",
    )
    rf_ranker.fit(X_rank, y_rank)
    importances = dict(zip(kept_after_corr, rf_ranker.feature_importances_))
    sorted_features = sorted(kept_after_corr, key=lambda f: importances[f], reverse=True)

    selected = sorted_features[: min(max_features, len(sorted_features))]
    top_importances = {f: round(float(importances[f]), 6) for f in selected[:20]}

    report = FeatureSelectionReport(
        initial_feature_count=initial_count,
        selected_feature_count=len(selected),
        dropped_zero_variance=dropped_var,
        dropped_high_correlation=dropped_corr,
        selected_features=selected,
        top_importances=top_importances,
    )
    return selected, report

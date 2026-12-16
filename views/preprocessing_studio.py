"""Module 3: Data Preprocessing & Feature Selection Studio."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from config.settings import AUTH_DB_PATH, MODELS_DIR
from src.auth_service import authorize
from src.preprocessing import prepare_ml_datasets, save_preprocessing_bundle


def render_preprocessing_studio() -> None:
    st.markdown("## Data Preprocessing & Feature Selection")
    st.caption("Leakage-free pipeline: Train/Val/Test split is performed BEFORE imputation, scaling, encoding, and feature selection.")

    try:
        authorize(st.session_state.get("auth_token"), "run_preprocessing", db_path=AUTH_DB_PATH, resource="preprocessing_studio")
    except PermissionError as exc:
        st.error(str(exc))
        return

    df = st.session_state.get("active_df")
    profile = st.session_state.get("dataset_profile")

    if df is None or not profile:
        st.info("Please load a dataset in **Dataset Management** first.")
        return

    c1, c2 = st.columns(2)
    with c1:
        remove_dups = st.checkbox("Remove exact duplicate rows before splitting", value=True)
    with c2:
        max_feats = st.slider("Maximum features to retain after selection", min_value=5, max_value=60, value=min(40, len(profile["feature_columns"])))

    if st.button("Run Leakage-Free Preprocessing Pipeline", type="primary"):
        with st.spinner("Splitting data and fitting preprocessing transformers on training split only..."):
            prepared = prepare_ml_datasets(df, remove_duplicates=remove_dups, max_features=max_feats)
            save_preprocessing_bundle(
                prepared=prepared,
                raw_feature_columns=profile["feature_columns"],
                numeric_columns=profile["numeric_columns"],
                categorical_columns=profile["categorical_columns"],
                output_dir=MODELS_DIR,
            )
            st.session_state["prepared_data"] = prepared
            st.success("Preprocessing pipeline fitted on Train split and persisted to `models/preprocessor.joblib`.")

    prepared = st.session_state.get("prepared_data")
    if prepared is not None:
        s = prepared.summary
        fs = prepared.feature_selection_report

        st.markdown("#### Before & After Preprocessing Summary")
        b1, b2, b3, b4 = st.columns(4)
        b1.metric("Raw Rows", f"{s.total_rows_before_dedup:,}")
        b2.metric("Duplicates Removed", f"{s.duplicates_removed:,}")
        b3.metric("Net Clean Rows", f"{s.total_rows_after_dedup:,}")
        b4.metric("Selected Features", f"{fs.selected_feature_count} / {fs.initial_feature_count}")

        m1, m2, m3 = st.columns(3)
        m1.metric("Train Split (70%)", f"{s.train_rows:,}")
        m2.metric("Validation Split (15%)", f"{s.val_rows:,}")
        m3.metric("Test Split (15%)", f"{s.test_rows:,}")

        st.markdown("#### Feature Selection Summary (Fitted on Training Split Only)")
        col_a, col_b = st.columns(2)
        with col_a:
            st.write("**Top Selected Features (by RF Importance on Train):**")
            imp_df = pd.DataFrame(
                [{"Feature": k, "RF Importance": round(v, 4)} for k, v in fs.top_importances.items()]
            )
            st.dataframe(imp_df, width='stretch', hide_index=True)
        with col_b:
            st.write("**Dropped Zero-Variance Features:**", fs.dropped_zero_variance or "None")
            st.write("**Dropped High-Collinearity Features (>0.98):**", fs.dropped_high_correlation or "None")
            st.write("**Imbalance Strategy:**", s.imbalance_strategy)
    else:
        eval_sum = st.session_state.get("eval_summary")
        if eval_sum and eval_sum.get("preprocessing_summary"):
            ps = eval_sum["preprocessing_summary"]
            st.info("Showing persisted preprocessing statistics from the active trained pipeline. Click the button above to re-run.")
            b1, b2, b3, b4 = st.columns(4)
            b1.metric("Raw Rows", f"{ps['total_rows_before_dedup']:,}")
            b2.metric("Duplicates Removed", f"{ps['duplicates_removed']:,}")
            b3.metric("Net Clean Rows", f"{ps['total_rows_after_dedup']:,}")
            b4.metric("Selected Features", f"{len(ps['selected_features'])}")

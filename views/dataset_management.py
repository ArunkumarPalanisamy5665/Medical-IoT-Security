"""Module 2: Dataset Management, Validation, and Exploratory Data Analysis."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from components.charts import plot_attack_donut
from components.theme import render_kpi_card
from config.settings import AUTH_DB_PATH, DATASETS_RAW_DIR, MAX_IN_MEMORY_ROWS, MODELS_DIR, THEME
from src.auth_service import authorize
from src.data_loader import discover_available_datasets, load_csv_dataset, save_dataset_profile


def render_dataset_management() -> None:
    st.markdown("## Dataset Management & Quality Profiling")
    st.caption("Upload or select a real Medical IoT CSV dataset (CICIoMT2024, WUSTL-EHMS-2020, or compatible schema).")

    try:
        authorize(st.session_state.get("auth_token"), "manage_datasets", db_path=AUTH_DB_PATH, resource="dataset_management")
    except PermissionError as exc:
        st.error(str(exc))
        return

    DATASETS_RAW_DIR.mkdir(parents=True, exist_ok=True)
    available = discover_available_datasets(DATASETS_RAW_DIR)

    col_sel, col_up = st.columns([1.2, 1.0])
    with col_sel:
        options = [p.name for p in available]
        selected_name = st.selectbox(
            "Available Raw Datasets in `datasets/raw/`",
            options=options if options else ["No CSV found"],
            disabled=not bool(options),
        )
        max_rows = st.number_input(
            "Max rows to load into memory (8 GB RAM safe cap)",
            min_value=1000,
            max_value=500000,
            value=MAX_IN_MEMORY_ROWS,
            step=10000,
        )
        if st.button("Load Selected Dataset", type="primary", disabled=not bool(options)):
            target_path = next(p for p in available if p.name == selected_name)
            with st.spinner(f"Loading and profiling {target_path.name}..."):
                df, val = load_csv_dataset(target_path, max_rows=int(max_rows))
                save_dataset_profile(val, MODELS_DIR)
                st.session_state["active_df"] = df
                st.session_state["dataset_profile"] = val.to_dict()
                st.success(f"Loaded {val.row_count_loaded:,} rows from {val.dataset_name} ({val.schema_type}).")

    with col_up:
        uploaded = st.file_uploader("Or Upload IoMT CSV Dataset", type=["csv"])
        if uploaded is not None:
            dest = DATASETS_RAW_DIR / uploaded.name
            dest.write_bytes(uploaded.getbuffer())
            with st.spinner(f"Validating uploaded file {uploaded.name}..."):
                df, val = load_csv_dataset(dest, max_rows=int(max_rows))
                save_dataset_profile(val, MODELS_DIR)
                st.session_state["active_df"] = df
                st.session_state["dataset_profile"] = val.to_dict()
                st.success(f"Uploaded & validated {uploaded.name} ({val.row_count_loaded:,} rows).")

    df = st.session_state.get("active_df")
    profile = st.session_state.get("dataset_profile")

    if not profile:
        st.info("Select or upload a dataset above to inspect features, missing values, duplicates, and class imbalance.")
        return

    for w in profile.get("warnings", []):
        st.warning(w)

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Loaded Rows", f"{profile['row_count_loaded']:,}", f"Total in file: {profile['row_count_total']:,}", THEME["accent_cyan"])
    with k2:
        render_kpi_card("Features Used", f"{len(profile['feature_columns'])}", f"Dropped IDs: {len(profile['dropped_identifier_columns'])}", THEME["accent_blue"])
    with k3:
        render_kpi_card("Missing / Inf", f"{profile['missing_values_total']} / {profile['infinite_values_total']}", "Handled on train split", THEME["medium_amber"])
    with k4:
        render_kpi_card("Imbalance Ratio", f"{profile['imbalance_ratio']}x", f"Duplicates: {profile['duplicate_rows']:,}", THEME["high_orange"])

    st.markdown("<br>", unsafe_allow_html=True)
    if df is not None:
        tab1, tab2, tab3 = st.tabs(["Dataset Preview", "Feature Statistics", "Class Distribution"])
        with tab1:
            st.dataframe(df.head(100), width='stretch')
        with tab2:
            stats_df = pd.DataFrame(
                {
                    "Column": df.columns,
                    "Dtype": [str(df[c].dtype) for c in df.columns],
                    "Missing": [int(df[c].isna().sum()) for c in df.columns],
                    "Unique": [int(df[c].nunique()) for c in df.columns],
                }
            )
            st.dataframe(stats_df, width='stretch', hide_index=True)
        with tab3:
            st.plotly_chart(plot_attack_donut(profile["category_distribution"], "Attack Category Distribution"), width='stretch')

"""Module 8: Explainable AI (SHAP Global & Individual Record Explanations)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from components.charts import plot_shap_bar
from config.settings import MODELS_DIR
from src.explainable_ai import explain_single_record
from src.model_training import load_trained_model
from src.prediction import transform_for_inference, validate_and_align_input
from src.preprocessing import load_preprocessing_bundle


def render_explainable_ai_view(eval_summary: dict | None, shap_summary: dict | None) -> None:
    st.markdown("## Explainable AI (SHAP Interpretability)")
    st.caption("Understand which network traffic flow features drive threat classifications globally and per record.")

    if not eval_summary:
        st.info("Train models first in **Model Training & Evaluation** to generate SHAP explanations.")
        return

    if shap_summary and shap_summary.get("feature_importance"):
        with st.container(border=True):
            st.markdown(f"**Global Feature Importance** (Computed over {shap_summary.get('samples_explained', 0)} test flows)")
            col_chart, col_tbl = st.columns([1.3, 1.0])
            with col_chart:
                st.plotly_chart(
                    plot_shap_bar(shap_summary["feature_importance"], "mean_abs_shap", "Top Features by Mean |SHAP|"),
                    width='stretch',
                )
            with col_tbl:
                st.dataframe(pd.DataFrame(shap_summary["feature_importance"][:15]), width='stretch', hide_index=True)

    st.markdown("### Individual Record Explanation")
    last_inputs = st.session_state.get("last_prediction_inputs")
    last_preds = st.session_state.get("last_predictions")

    if last_inputs is None or last_preds is None or last_inputs.empty:
        st.info("Run a **Batch CSV Prediction** in Threat Prediction to inspect individual record SHAP explanations.")
        return

    rec_idx = st.number_input("Select Predicted Record Index", min_value=0, max_value=len(last_inputs) - 1, value=0, step=1)
    if st.button("Explain Selected Record", type="primary"):
        bundle = load_preprocessing_bundle(MODELS_DIR)
        best_model_name = eval_summary.get("best_binary_model", "Random Forest")
        raw_model = load_trained_model("binary", best_model_name, raw=True, models_dir=MODELS_DIR)

        aligned, _ = validate_and_align_input(last_inputs, bundle)
        X_all = transform_for_inference(aligned, bundle)
        explanation = explain_single_record(
            raw_model=raw_model,
            X_background=X_all,
            X_record=X_all[int(rec_idx)],
            feature_names=bundle["selected_feature_names"],
        )

        pred_row = last_preds.iloc[int(rec_idx)]
        st.markdown(
            f"**Record #{int(rec_idx)}:** Predicted **{pred_row['Prediction']}** ({pred_row['Attack_Category']}) | "
            f"Risk Score: **{pred_row['Risk_Score']}/100 ({pred_row['Risk_Level']})**"
        )
        st.info(explanation["narrative"])
        st.plotly_chart(
            plot_shap_bar(explanation["top_factors"], "shap_value", f"Local SHAP Feature Contributions (Record #{int(rec_idx)})"),
            width='stretch',
        )
        st.dataframe(pd.DataFrame(explanation["top_factors"]), width='stretch', hide_index=True)

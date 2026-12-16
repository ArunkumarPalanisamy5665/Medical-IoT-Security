"""Modules 6 & 7: Cybersecurity Threat Prediction & Intelligent Risk Assessment."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from components.charts import plot_attack_donut
from components.theme import render_risk_badge
from config.settings import MODELS_DIR
from src.prediction import predict_records
from src.preprocessing import load_preprocessing_bundle
from src.risk_assessment import compute_risk_assessment


def render_threat_prediction(eval_summary: dict | None) -> None:
    st.markdown("## Cybersecurity Threat Prediction & Risk Assessment")
    st.caption("Predict Normal vs Malicious traffic, classify supported attack categories, and compute 0-100 cybersecurity risk scores.")

    if not eval_summary:
        st.info("Train or load models in **Model Training & Evaluation** first.")
        return

    try:
        bundle = load_preprocessing_bundle(MODELS_DIR)
    except FileNotFoundError:
        st.error("Preprocessing bundle missing. Please run preprocessing and training.")
        return

    bin_models = list(eval_summary.get("binary_metrics", {}).keys())
    multi_models = list(eval_summary.get("multiclass_metrics", {}).keys())

    c1, c2 = st.columns(2)
    with c1:
        sel_bin = st.selectbox("Binary Detection Model", options=bin_models, index=bin_models.index(eval_summary["best_binary_model"]) if eval_summary["best_binary_model"] in bin_models else 0)
    with c2:
        sel_multi = st.selectbox("Multiclass Attack Classifier", options=multi_models, index=multi_models.index(eval_summary["best_multiclass_model"]) if eval_summary["best_multiclass_model"] in multi_models else 0)

    tab_batch, tab_single = st.tabs(["Batch CSV Prediction", "Single-Record Interactive Prediction"])

    with tab_batch:
        uploaded = st.file_uploader("Upload Unseen IoMT Flow CSV for Batch Prediction", type=["csv"], key="pred_csv")
        use_sample = st.button("Run Demo Batch (200 flows from active dataset)")
        st.caption("Demo mode samples 200 flows from the loaded dataset (seed=42). Upload an external CSV above for unseen evaluation. Model Confidence is a calibrated score, not a clinically or empirically validated attack probability.")

        target_df = None
        if uploaded is not None:
            target_df = pd.read_csv(uploaded, low_memory=False)
        elif use_sample:
            active_df = st.session_state.get("active_df")
            if active_df is not None:
                target_df = active_df.drop(columns=["binary_label", "attack_category"], errors="ignore").sample(
                    n=min(200, len(active_df)), random_state=42
                )
            else:
                st.warning("No active dataset in session. Upload a CSV above or load a dataset in Dataset Management.")

        if target_df is not None:
            try:
                results_df, warnings_list = predict_records(
                    target_df,
                    binary_model_name=sel_bin,
                    multiclass_model_name=sel_multi,
                    models_dir=MODELS_DIR,
                )
                for w in warnings_list:
                    st.warning(w)

                st.session_state["last_predictions"] = results_df
                st.session_state["last_prediction_inputs"] = target_df.reset_index(drop=True)

                mal_count = int((results_df["Prediction"] == "Malicious").sum())
                st.success(f"Predicted {len(results_df):,} records — {mal_count:,} Malicious ({mal_count/len(results_df)*100:.1f}%), {len(results_df) - mal_count:,} Normal.")

                display_preds = results_df.rename(
                    columns={
                        "Record_Index": "Record #",
                        "Attack_Category": "Attack Category",
                        "Confidence_Pct": "Model Confidence (%)",
                        "Risk_Score": "Risk Score (0-100)",
                        "Risk_Level": "Risk Tier",
                        "Risk_Explanation": "Risk Explanation",
                        "Top_Recommendation": "Primary Control",
                    }
                )
                col_tbl, col_viz = st.columns([1.45, 1.0])
                with col_tbl:
                    st.dataframe(display_preds, width='stretch', hide_index=True)
                with col_viz:
                    risk_dist = results_df["Risk_Level"].value_counts().to_dict()
                    st.plotly_chart(plot_attack_donut(risk_dist, "Predicted Risk Tier Distribution"), width='stretch')

                st.download_button(
                    "Download Prediction Results (CSV)",
                    data=results_df.to_csv(index=False).encode("utf-8"),
                    file_name="iomt_threat_predictions.csv",
                    mime="text/csv",
                )
            except Exception as exc:
                st.error(f"Prediction failed: {exc}")

    with tab_single:
        st.write("Enter values for key selected features (remaining schema features default to training medians):")
        selected_feats = bundle["selected_feature_names"][:10]
        active_df = st.session_state.get("active_df")
        defaults = {}
        if active_df is not None:
            for f in selected_feats:
                if f in active_df.columns and pd.api.types.is_numeric_dtype(active_df[f]):
                    defaults[f] = float(active_df[f].median())
                else:
                    defaults[f] = 0.0
        else:
            defaults = {f: 0.0 for f in selected_feats}

        with st.form("single_record_form"):
            cols = st.columns(2)
            user_vals = {}
            for idx, feat in enumerate(selected_feats):
                with cols[idx % 2]:
                    user_vals[feat] = st.number_input(feat, value=float(defaults.get(feat, 0.0)), format="%.4f")
            submitted = st.form_submit_button("Predict & Assess Risk", type="primary")

        if submitted:
            row_df = pd.DataFrame([user_vals])
            res_df, _ = predict_records(row_df, binary_model_name=sel_bin, multiclass_model_name=sel_multi, models_dir=MODELS_DIR)
            row = res_df.iloc[0]
            risk_obj = compute_risk_assessment(
                is_malicious=(row["Prediction"] == "Malicious"),
                attack_category=row["Attack_Category"],
                model_confidence=row["Confidence_Pct"] / 100.0,
            )

            with st.container(border=True):
                st.markdown(
                    f"### Result: **{row['Prediction']}** ({row['Attack_Category']}) &nbsp; {render_risk_badge(row['Risk_Level'])}",
                    unsafe_allow_html=True,
                )
                m1, m2, m3 = st.columns(3)
                m1.metric("Risk Score", f"{row['Risk_Score']} / 100")
                m2.metric("Calibrated Confidence", f"{row['Confidence_Pct']}%")
                m3.metric("Severity Weight", f"{risk_obj.severity_weight}")
                st.write("**Risk Explanation:**", risk_obj.explanation)
                st.write("**Recommended Security Actions:**")
                for rec in risk_obj.recommendations:
                    st.write(f"- {rec}")
                st.caption(risk_obj.disclaimer)

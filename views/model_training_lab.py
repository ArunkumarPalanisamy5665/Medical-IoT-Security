"""Modules 4 & 5: Machine Learning Model Training & Independent Evaluation."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from components.charts import plot_confusion_matrix, plot_model_comparison_bar
from config.settings import AUTH_DB_PATH, MODELS_DIR
from src.auth_service import authorize, has_permission
from src.explainable_ai import compute_global_shap_summary, save_shap_summary
from src.model_training import SUPPORTED_MODELS, load_trained_model, train_and_evaluate_all
from src.report_generator import build_summary_dataframe


def render_model_training_lab(eval_summary: dict | None) -> None:
    st.markdown("## Machine Learning Model Training & Evaluation")
    st.caption(
        "Train and benchmark Logistic Regression, Decision Tree, Random Forest, and XGBoost. "
        "Model selection prioritizes Validation Macro F1-score; final metrics are reported on the independent Test split."
    )

    token = st.session_state.get("auth_token")
    try:
        user = authorize(token, "view_model_eval", db_path=AUTH_DB_PATH, resource="model_training_lab")
    except PermissionError as exc:
        st.error(str(exc))
        return

    can_train = has_permission(user["role"], "train_models")
    prepared = st.session_state.get("prepared_data")

    if can_train:
        with st.expander("Training Configuration", expanded=prepared is not None):
            c1, c2, c3 = st.columns(3)
            with c1:
                selected_models = st.multiselect(
                    "Algorithms to Train",
                    options=SUPPORTED_MODELS,
                    default=SUPPORTED_MODELS,
                )
                calibrate = st.checkbox("Calibrate Probabilities (Platt Sigmoid on Val)", value=True)
            with c2:
                rf_trees = st.slider("Random Forest Estimators", 40, 250, 120, step=20)
                dt_depth = st.slider("Decision Tree Max Depth", 4, 30, 14, step=2)
            with c3:
                xgb_trees = st.slider("XGBoost Estimators", 50, 300, 150, step=25)
                xgb_lr = st.select_slider("XGBoost Learning Rate", options=[0.03, 0.05, 0.1, 0.2], value=0.1)

            if prepared is None:
                st.info("Run **Data Preprocessing** first (or load an already-trained session) to train new models.")
            else:
                if st.button("Train & Evaluate All Selected Models", type="primary", disabled=not selected_models):
                    authorize(token, "train_models", db_path=AUTH_DB_PATH, resource="train_and_evaluate_all")
                    prog = st.progress(0.0, text="Initializing training...")
                    params = {
                        "Random Forest": {"n_estimators": rf_trees},
                        "Decision Tree": {"max_depth": dt_depth},
                        "XGBoost": {"n_estimators": xgb_trees, "learning_rate": xgb_lr},
                    }
                    summary = train_and_evaluate_all(
                        prepared=prepared,
                        model_names=selected_models,
                        model_params=params,
                        calibrate_probabilities=calibrate,
                        models_dir=MODELS_DIR,
                        progress_callback=lambda msg, pct: prog.progress(min(max(pct, 0.0), 1.0), text=msg),
                    )
                    prog.progress(0.95, text="Computing global SHAP feature importance...")
                    best_raw = load_trained_model("binary", summary["best_binary_model"], raw=True, models_dir=MODELS_DIR)
                    shap_sum = compute_global_shap_summary(
                        raw_model=best_raw,
                        X_sample=prepared.X_test,
                        feature_names=prepared.selected_feature_names,
                    )
                    save_shap_summary(shap_sum, MODELS_DIR)
                    prog.progress(1.0, text="Training & evaluation complete!")
                    st.session_state["eval_summary"] = summary
                    st.session_state["shap_summary"] = shap_sum
                    eval_summary = summary
                    st.success(
                        f"Complete! Best Binary Model: **{summary['best_binary_model']}** | "
                        f"Best Multiclass Model: **{summary['best_multiclass_model']}**"
                    )
    else:
        st.info("Read-Only Evaluation View: Model training and retraining are restricted to **Admin** users.")

    if not eval_summary:
        st.info("No evaluation results available yet.")
        return

    task_tab_bin, task_tab_multi = st.tabs(["Binary Classification (Normal vs Malicious)", "Multiclass Classification (Attack Categories)"])

    for tab, key, best_key in [
        (task_tab_bin, "binary_metrics", "best_binary_model"),
        (task_tab_multi, "multiclass_metrics", "best_multiclass_model"),
    ]:
        with tab:
            st.markdown(f"**Selected Best Model (by Validation Macro-F1):** `{eval_summary.get(best_key, 'N/A')}` — *ROC-AUC is computed from predicted probabilities.*")
            df_m = build_summary_dataframe(eval_summary, key)
            display_df = df_m.rename(
                columns={
                    "Val_Macro_F1": "Val Macro-F1",
                    "Test_Accuracy": "Test Accuracy",
                    "Test_Precision_Macro": "Test Precision",
                    "Test_Recall_Macro": "Test Recall",
                    "Test_F1_Macro": "Test Macro-F1",
                    "Test_F1_Weighted": "Test Weighted-F1",
                    "Test_FPR": "FPR",
                    "Test_FNR": "FNR",
                    "Test_ROC_AUC": "ROC-AUC",
                    "Train_Time_Sec": "Train (s)",
                    "Predict_Time_Sec": "Predict (s)",
                }
            )
            best_name = eval_summary.get(best_key, "")
            display_df["Status"] = display_df["Model"].apply(lambda m: "★ Best" if m == best_name else "-")
            st.dataframe(display_df, width='stretch', hide_index=True)

            col_chart, col_cm = st.columns([1.2, 1.0])
            with col_chart:
                st.plotly_chart(plot_model_comparison_bar(df_m, "Algorithm Comparison (Test Split)"), width='stretch')
            with col_cm:
                avail_models = list(eval_summary.get(key, {}).keys())
                inspect_m = st.selectbox(f"Inspect Confusion Matrix ({key})", options=avail_models, key=f"cm_sel_{key}")
                cm_data = eval_summary[key][inspect_m]["test"]["confusion_matrix"]
                cls_names = eval_summary[key][inspect_m]["test"]["class_names"]
                st.plotly_chart(plot_confusion_matrix(cm_data, cls_names, f"{inspect_m} Confusion Matrix"), width='stretch')

            with st.expander("Per-Class Classification Report"):
                rep = eval_summary[key][inspect_m]["test"]["classification_report"]
                rep_df = pd.DataFrame(rep).transpose()
                st.dataframe(rep_df, width='stretch')

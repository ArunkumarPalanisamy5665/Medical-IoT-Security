"""Recorded Dataset Replay Simulation View (Hardware-Free Held-Out CICIoMT2024 Stream)."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from components.charts import PLOTLY_LAYOUT_BASE, plot_attack_donut, plot_shap_bar
from components.theme import render_risk_badge
from config.settings import MODELS_DIR, REPORTS_DIR, THEME
from src.explainable_ai import explain_single_record
from src.prediction import (
    get_cached_bundle,
    get_cached_model,
    transform_for_inference,
    validate_and_align_input,
)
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
from src.report_generator import export_csv_report, export_pdf_report
from src.risk_assessment import compute_risk_assessment


@st.cache_data(show_spinner=False)
def _get_heldout_pool(df_hash: int, df: pd.DataFrame) -> pd.DataFrame:
    return build_heldout_replay_pool(df)


def _plot_replay_timeline(history_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    if not history_df.empty:
        colors = [
            THEME["critical_red"] if r >= 75 else THEME["high_orange"] if r >= 50 else THEME["medium_amber"] if r >= 25 else THEME["normal_green"]
            for r in history_df["Risk_Score"]
        ]
        fig.add_trace(
            go.Scatter(
                x=history_df["Step"],
                y=history_df["Risk_Score"],
                mode="lines+markers",
                name="Risk Score (0-100)",
                line=dict(color=THEME["accent_cyan"], width=2),
                marker=dict(color=colors, size=8),
                text=[
                    f"Step {s}: Actual={a} | Pred={p}"
                    for s, a, p in zip(
                        history_df["Step"],
                        history_df["Actual_Category"],
                        history_df["Predicted_Category"],
                    )
                ],
                hoverinfo="text+y",
            )
        )
    fig.update_layout(
        **PLOTLY_LAYOUT_BASE,
        title="Live Replay Risk Score Timeline (Held-Out Test Flows)",
        xaxis=dict(gridcolor=THEME["border"], title="Replayed Flow Step"),
        yaxis=dict(gridcolor=THEME["border"], title="Risk Score (0-100)", range=[0, 105]),
        height=310,
    )
    return fig


def _render_replay_body(
    state: ReplaySessionState,
    stream_df: pd.DataFrame,
    sel_bin: str,
    sel_multi: str,
    eval_summary: dict,
    dataset_profile: dict | None,
    shap_summary: dict | None,
) -> None:
    if state.status == "running":
        step_replay(
            state=state,
            stream_df=stream_df,
            binary_model_name=sel_bin,
            multiclass_model_name=sel_multi,
            models_dir=MODELS_DIR,
        )

    # KPI Row
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Replayed Flows", f"{state.replayed_count} / {state.total_records}")
    k2.metric(
        "Binary Accuracy",
        f"{state.binary_accuracy_pct:.1f}%",
        delta=f"{state.correct_binary} ok / {state.incorrect_binary} err",
    )
    k3.metric(
        "Category Accuracy",
        f"{state.category_accuracy_pct:.1f}%",
        delta=f"{state.correct_category} ok / {state.incorrect_category} err",
    )
    mal_count = sum(1 for r in state.history if r["Predicted_Binary"] == "Malicious")
    k4.metric("Malicious Detected", f"{mal_count}")
    mean_lat = (
        round(sum(r["Latency_Ms"] for r in state.history) / len(state.history), 2)
        if state.history
        else 0.0
    )
    k5.metric("Mean Inference", f"{mean_lat} ms/flow")

    status_badge = {
        "idle": "● Idle — Ready to Start",
        "running": "● Streaming Held-Out Records...",
        "paused": "⏸ Paused",
        "stopped": "■ Stopped / Completed",
    }.get(state.status, state.status)
    st.caption(f"**Replay Status:** {status_badge} | **Scenario:** `{state.scenario}`")

    if not state.history:
        st.info("Press **Start** to begin replaying genuine held-out CICIoMT2024 test flows through the trained ML pipeline.")
        return

    hist_df = pd.DataFrame(state.history)

    c_chart1, c_chart2 = st.columns([1.45, 1.0])
    with c_chart1:
        with st.container(border=True):
            st.plotly_chart(_plot_replay_timeline(hist_df), width="stretch")
    with c_chart2:
        with st.container(border=True):
            cat_dist = hist_df["Predicted_Category"].value_counts().to_dict()
            st.plotly_chart(
                plot_attack_donut(cat_dist, "Predicted Category Distribution"),
                width="stretch",
            )

    with st.container(border=True):
        st.markdown("#### Live Prediction History (Newest First)")
        display_df = hist_df.iloc[::-1].rename(
            columns={
                "Step": "Step #",
                "Actual_Binary": "Actual Binary",
                "Predicted_Binary": "Pred Binary",
                "Binary_Match": "Bin Match",
                "Actual_Category": "Actual Category",
                "Predicted_Category": "Pred Category",
                "Category_Match": "Cat Match",
                "Confidence_Pct": "Prob/Conf (%)",
                "Risk_Score": "Risk Score",
                "Risk_Level": "Severity",
                "Top_Recommendation": "Primary Control",
                "Latency_Ms": "Latency (ms)",
            }
        )
        st.dataframe(display_df, width="stretch", hide_index=True, height=280)

    # Deep-dive SHAP & Defensive Recommendations for a selected replayed record
    with st.container(border=True):
        st.markdown("#### Replayed Record Inspection: Risk, SHAP Explanation & Defensive Controls")
        max_step = len(state.history)
        sel_step = st.number_input(
            "Select Replayed Step #",
            min_value=1,
            max_value=max_step,
            value=max_step,
            step=1,
            key="replay_inspect_step",
        )
        rec = state.history[int(sel_step) - 1]
        risk_obj = compute_risk_assessment(
            is_malicious=(rec["Predicted_Binary"] == "Malicious"),
            attack_category=rec["Predicted_Category"],
            model_confidence=rec["Confidence_Pct"] / 100.0,
        )
        st.markdown(
            f"**Step #{rec['Step']}** — Actual: `{rec['Actual_Category']}` | "
            f"Predicted: **{rec['Predicted_Category']}** (`{rec['Confidence_Pct']}%`) &nbsp; "
            f"{render_risk_badge(rec['Risk_Level'])} &nbsp; **Risk Score:** `{rec['Risk_Score']} / 100`",
            unsafe_allow_html=True,
        )
        st.write("**Defensive Recommendations:**")
        for ctrl in risk_obj.recommendations:
            st.write(f"- {ctrl}")

        if st.button("Compute SHAP Explanation for Selected Step", key="replay_shap_btn"):
            try:
                bundle = get_cached_bundle(MODELS_DIR)
                raw_model = get_cached_model("binary", sel_bin, raw=True, models_dir=MODELS_DIR)
                inputs_df = pd.DataFrame(state.input_rows)
                aligned, _ = validate_and_align_input(inputs_df, bundle)
                X_all = transform_for_inference(aligned, bundle)
                explanation = explain_single_record(
                    raw_model=raw_model,
                    X_background=X_all,
                    X_record=X_all[int(sel_step) - 1],
                    feature_names=bundle["selected_feature_names"],
                )
                st.plotly_chart(
                    plot_shap_bar(
                        explanation["contributions"],
                        "shap_value",
                        f"Local SHAP Feature Contributions (Step #{sel_step})",
                    ),
                    width="stretch",
                )
            except Exception as exc:
                st.error(f"SHAP explanation failed: {exc}")

    # Export Replay Report (CSV & PDF)
    with st.container(border=True):
        st.markdown("#### Export Replay Assessment Report")
        ex1, ex2 = st.columns(2)
        with ex1:
            st.download_button(
                "Download Replay History (CSV)",
                data=hist_df.to_csv(index=False).encode("utf-8"),
                file_name="iomt_replay_assessment.csv",
                mime="text/csv",
                key="replay_csv_dl",
            )
        with ex2:
            if st.button("Generate Replay PDF Report", key="replay_pdf_gen"):
                export_csv_report(eval_summary, predictions_df=hist_df, output_dir=REPORTS_DIR)
                pdf_path = export_pdf_report(
                    dataset_profile=dataset_profile or {"dataset_name": "CICIoMT2024 Held-Out Replay"},
                    eval_summary=eval_summary,
                    shap_summary=shap_summary,
                    output_dir=REPORTS_DIR,
                )
                st.session_state["replay_pdf_path"] = str(pdf_path)
                st.success(f"Saved PDF report `{pdf_path.name}`.")
            if st.session_state.get("replay_pdf_path"):
                with open(st.session_state["replay_pdf_path"], "rb") as f:
                    st.download_button(
                        "Download Replay PDF Report",
                        data=f.read(),
                        file_name="iomt_replay_security_report.pdf",
                        mime="application/pdf",
                        key="replay_pdf_dl",
                    )


def render_dataset_replay(
    eval_summary: dict | None,
    dataset_profile: dict | None,
    shap_summary: dict | None,
    active_df: pd.DataFrame | None,
) -> None:
    st.markdown("## Recorded Dataset Replay Simulation")
    st.info(
        "**Recorded Dataset Replay Simulation — No Live Medical Device Connection.** "
        "Replays genuine unseen flows from the 15% held-out `CICIoMT2024` test split. "
        "Ground-truth labels are stripped prior to inference and used strictly for post-prediction evaluation."
    )

    if not eval_summary:
        st.warning("Train or load models in **Model Training & Eval** before running replay.")
        return

    if active_df is None or active_df.empty:
        st.warning("No active dataset loaded. Load `CICIoMT2024_dataset.csv` in **Dataset Management**.")
        return

    if "replay_state" not in st.session_state:
        st.session_state["replay_state"] = ReplaySessionState()
    state: ReplaySessionState = st.session_state["replay_state"]

    heldout_pool = _get_heldout_pool(len(active_df), active_df)

    bin_models = list(eval_summary.get("binary_metrics", {}).keys())
    multi_models = list(eval_summary.get("multiclass_metrics", {}).keys())

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1.3, 1.0, 1.0, 1.0])
        with c1:
            scenario = st.selectbox(
                "Traffic Scenario",
                options=REPLAY_SCENARIOS,
                index=REPLAY_SCENARIOS.index(state.scenario) if state.scenario in REPLAY_SCENARIOS else 0,
                disabled=(state.status == "running"),
            )
        with c2:
            sel_bin = st.selectbox(
                "Binary Model",
                options=bin_models,
                index=bin_models.index(eval_summary["best_binary_model"]) if eval_summary.get("best_binary_model") in bin_models else 0,
                disabled=(state.status == "running"),
            )
        with c3:
            sel_multi = st.selectbox(
                "Multiclass Model",
                options=multi_models,
                index=multi_models.index(eval_summary["best_multiclass_model"]) if eval_summary.get("best_multiclass_model") in multi_models else 0,
                disabled=(state.status == "running"),
            )
        with c4:
            max_records = st.slider("Stream Length", min_value=10, max_value=120, value=40, step=10, disabled=(state.status == "running"))

        s1, s2 = st.columns(2)
        with s1:
            interval_sec = st.slider("Replay Interval (seconds)", min_value=0.2, max_value=3.0, value=float(state.interval_sec), step=0.2)
            state.interval_sec = interval_sec
        with s2:
            batch_size = st.slider("Flows per Tick", min_value=1, max_value=5, value=int(state.batch_size), step=1)
            state.batch_size = batch_size

        stream_df = filter_replay_scenario(heldout_pool, scenario=scenario, max_records=max_records)

        b1, b2, b3, b4, b5 = st.columns(5)
        with b1:
            if st.button("▶ Start", type="primary", disabled=(state.status == "running" or stream_df.empty), width="stretch"):
                start_replay(state, total_records=len(stream_df), scenario=scenario)
                st.rerun()
        with b2:
            if st.button("⏸ Pause", disabled=(state.status != "running"), width="stretch"):
                pause_replay(state)
                st.rerun()
        with b3:
            if st.button("⏯ Resume", disabled=(state.status != "paused"), width="stretch"):
                resume_replay(state)
                st.rerun()
        with b4:
            if st.button("⏹ Stop", disabled=(state.status not in {"running", "paused"}), width="stretch"):
                stop_replay(state)
                st.rerun()
        with b5:
            if st.button("↺ Reset", width="stretch"):
                reset_replay(state, total_records=len(stream_df), scenario=scenario)
                st.rerun()

    if state.status == "running":
        @st.fragment(run_every=state.interval_sec)
        def _live_tick():
            _render_replay_body(state, stream_df, sel_bin, sel_multi, eval_summary, dataset_profile, shap_summary)
            if state.status != "running":
                st.rerun()

        _live_tick()
    else:
        _render_replay_body(state, stream_df, sel_bin, sel_multi, eval_summary, dataset_profile, shap_summary)

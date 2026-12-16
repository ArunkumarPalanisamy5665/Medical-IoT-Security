"""Module 1: Security Overview Dashboard (NIDS-style executive view)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from components.charts import plot_attack_donut, plot_traffic_overview_trend
from components.theme import render_kpi_card, render_risk_badge
from config.settings import THEME
from src.risk_assessment import compute_risk_assessment


def render_overview_dashboard(
    dataset_profile: dict | None,
    eval_summary: dict | None,
    active_df: pd.DataFrame | None,
) -> None:
    st.markdown("## Security Overview Dashboard")
    st.caption(
        "Dataset-based cybersecurity assessment summary computed from the loaded CICIoMT2024 subset and evaluated ML models."
    )

    if not dataset_profile:
        st.info("No dataset profile found yet. Go to **Dataset Management** to load or upload an IoMT CSV dataset.")
        return

    total_records = dataset_profile.get("row_count_loaded", 0)
    bin_dist = dataset_profile.get("binary_distribution", {})
    normal_cnt = bin_dist.get("Normal", 0)
    malicious_cnt = bin_dist.get("Malicious", 0)
    cat_dist = dataset_profile.get("category_distribution", {})
    attack_cats = [k for k in cat_dist.keys() if k.lower() not in {"normal", "benign"}]

    best_bin = eval_summary.get("best_binary_model", "Not trained") if eval_summary else "Not trained"
    best_f1 = (
        eval_summary["binary_metrics"][best_bin]["test"]["f1_macro"]
        if eval_summary and best_bin in eval_summary.get("binary_metrics", {})
        else None
    )

    # Top 5 KPI Cards (matching NIDS reference layout)
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_kpi_card("Dataset Records", f"{total_records:,}", f"Schema: {dataset_profile.get('schema_type', 'IoMT')}", THEME["accent_cyan"])
    with c2:
        pct_norm = (normal_cnt / max(total_records, 1)) * 100
        render_kpi_card("Normal Flows", f"{normal_cnt:,}", f"{pct_norm:.1f}% of dataset", THEME["normal_green"])
    with c3:
        pct_mal = (malicious_cnt / max(total_records, 1)) * 100
        render_kpi_card("Malicious Flows", f"{malicious_cnt:,}", f"{pct_mal:.1f}% of dataset", THEME["critical_red"])
    with c4:
        render_kpi_card("Attack Categories", f"{len(attack_cats)}", ", ".join(attack_cats) or "None", THEME["medium_amber"])
    with c5:
        f1_txt = f"Test Macro-F1: {best_f1:.4f}" if best_f1 is not None else "Train models in Lab"
        render_kpi_card("Best Detector", best_bin, f1_txt, THEME["accent_blue"])

    st.markdown("<br>", unsafe_allow_html=True)

    # Middle Row: Traffic Overview Trend + Top Attack Types Donut
    left_col, right_col = st.columns([1.45, 1.0])
    with left_col:
        with st.container(border=True):
            if active_df is not None and "binary_label" in active_df.columns:
                n_buckets = 12
                idx_splits = np.array_split(active_df["binary_label"].to_numpy(), n_buckets)
                trend_rows = []
                for i, seg in enumerate(idx_splits, start=1):
                    trend_rows.append(
                        {
                            "Segment": f"S{i}",
                            "Normal": int((seg == 0).sum()),
                            "Malicious": int((seg == 1).sum()),
                        }
                    )
                st.plotly_chart(plot_traffic_overview_trend(pd.DataFrame(trend_rows)), width='stretch')
            else:
                st.info("Load the dataset into session via Dataset Management to render segment trends.")

    with right_col:
        with st.container(border=True):
            st.plotly_chart(plot_attack_donut(cat_dist, "Traffic & Attack Categories"), width='stretch')

    # Bottom Row: Cybersecurity Risk Distribution + Model Performance Summary
    b_left, b_right = st.columns([1.3, 1.0])
    with b_left:
        with st.container(border=True):
            st.markdown('<div class="nids-section-title">Cybersecurity Risk Assessment Breakdown</div>', unsafe_allow_html=True)
            risk_rows = []
            for cat, cnt in cat_dist.items():
                is_mal = cat.lower() not in {"normal", "benign"}
                res = compute_risk_assessment(is_malicious=is_mal, attack_category=cat, model_confidence=0.90 if is_mal else 0.95)
                risk_rows.append(
                    {
                        "Category": cat,
                        "Records": f"{cnt:,}",
                        "Baseline Risk Score": f"{res.risk_score:.1f} / 100",
                        "Risk Tier": res.risk_level,
                        "Primary Control": res.recommendations[0] if res.recommendations else "-",
                    }
                )
            st.dataframe(pd.DataFrame(risk_rows), width='stretch', hide_index=True)

    with b_right:
        with st.container(border=True):
            st.markdown('<div class="nids-section-title">Model Performance Summary (Test Split)</div>', unsafe_allow_html=True)
            if eval_summary and eval_summary.get("binary_metrics"):
                for m_name, splits in eval_summary["binary_metrics"].items():
                    tm = splits["test"]
                    st.markdown(f"**{m_name}** — Macro-F1: `{tm['f1_macro']:.4f}` | Acc: `{tm['accuracy']:.4f}` | FPR: `{tm['fpr']:.4f}`")
                    st.progress(min(max(float(tm["f1_macro"]), 0.0), 1.0))
            else:
                st.warning("Models not trained yet. Visit **Model Training & Evaluation** to run benchmarking.")

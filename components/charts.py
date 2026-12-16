"""Reusable dark-theme Plotly charts matching the enterprise NIDS dashboard."""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from config.settings import THEME

PLOTLY_LAYOUT_BASE = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(color=THEME["text_primary"], family="Inter, sans-serif", size=12),
    margin=dict(l=20, r=20, t=36, b=20),
)


def plot_traffic_overview_trend(df_profile_series: pd.DataFrame) -> go.Figure:
    """Plot Normal vs Malicious traffic distribution across dataset segments (buckets)."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=df_profile_series["Segment"],
            y=df_profile_series["Normal"],
            mode="lines+markers",
            name="Normal Traffic",
            line=dict(color=THEME["accent_blue"], width=2.5),
            marker=dict(size=6),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=df_profile_series["Segment"],
            y=df_profile_series["Malicious"],
            mode="lines+markers",
            name="Malicious Traffic",
            line=dict(color=THEME["critical_red"], width=2.5),
            marker=dict(size=6),
        )
    )
    fig.update_layout(
        **{**PLOTLY_LAYOUT_BASE, "margin": dict(l=20, r=20, t=58, b=20)},
        title=dict(text="Traffic Overview Across Dataset Segments", y=0.96),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
        xaxis=dict(gridcolor=THEME["border"], title="Dataset Segment (Index Window)"),
        yaxis=dict(gridcolor=THEME["border"], title="Flow Records"),
        height=330,
    )
    return fig


def plot_attack_donut(category_dist: Dict[str, int], title: str = "Attack & Traffic Distribution") -> go.Figure:
    """Donut chart matching the Top Attack Types / Risk Tier widget in the NIDS dashboard."""
    labels = list(category_dist.keys())
    values = list(category_dist.values())
    semantic_map = {
        "normal": THEME["normal_green"],
        "benign": THEME["normal_green"],
        "low": THEME["normal_green"],
        "medium": THEME["medium_amber"],
        "high": THEME["high_orange"],
        "critical": THEME["critical_red"],
    }
    fallback_colors = [
        THEME["accent_blue"],
        THEME["critical_red"],
        THEME["medium_amber"],
        THEME["high_orange"],
        THEME["accent_purple"],
        THEME["accent_cyan"],
    ]
    palette = [
        semantic_map.get(lbl.strip().lower(), fallback_colors[idx % len(fallback_colors)])
        for idx, lbl in enumerate(labels)
    ]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.62,
                marker=dict(colors=palette, line=dict(color=THEME["bg_surface"], width=2)),
                textinfo="percent+label",
                textfont=dict(color=THEME["text_primary"], size=11),
            )
        ]
    )
    total = sum(values)
    fig.update_layout(
        **PLOTLY_LAYOUT_BASE,
        title=title,
        showlegend=True,
        legend=dict(font=dict(size=11)),
        annotations=[
            dict(
                text=f"<b>{total:,}</b><br>Total",
                x=0.5,
                y=0.5,
                font_size=14,
                font_color=THEME["text_primary"],
                showarrow=False,
            )
        ],
        height=320,
    )
    return fig


def plot_model_comparison_bar(df_metrics: pd.DataFrame, title: str = "Model Performance Comparison") -> go.Figure:
    """Grouped bar chart comparing Accuracy, Macro-F1, Recall, and ROC-AUC."""
    melted = df_metrics.melt(
        id_vars=["Model"],
        value_vars=[c for c in ["Test_Accuracy", "Test_F1_Macro", "Test_Recall_Macro", "Test_ROC_AUC"] if c in df_metrics.columns],
        var_name="Metric",
        value_name="Score",
    ).dropna()

    fig = px.bar(
        melted,
        x="Model",
        y="Score",
        color="Metric",
        barmode="group",
        color_discrete_sequence=[
            THEME["accent_blue"],
            THEME["accent_cyan"],
            THEME["normal_green"],
            THEME["accent_purple"],
        ],
    )
    fig.update_layout(
        **PLOTLY_LAYOUT_BASE,
        title=title,
        yaxis=dict(range=[0, 1.05], gridcolor=THEME["border"]),
        xaxis=dict(gridcolor=THEME["border"]),
        height=340,
    )
    return fig


def plot_confusion_matrix(cm: List[List[int]], class_names: List[str], title: str = "Confusion Matrix") -> go.Figure:
    """Interactive dark-mode confusion matrix heatmap."""
    z = np.array(cm)
    fig = px.imshow(
        z,
        x=class_names,
        y=class_names,
        text_auto=True,
        color_continuous_scale="Blues",
        aspect="auto",
    )
    fig.update_layout(
        **PLOTLY_LAYOUT_BASE,
        title=title,
        xaxis_title="Predicted Label",
        yaxis_title="True Label",
        height=340,
    )
    return fig


def plot_shap_bar(items: List[Dict[str, Any]], value_key: str, title: str) -> go.Figure:
    """Horizontal bar chart for global or local SHAP feature contributions."""
    df = pd.DataFrame(items[:15]).iloc[::-1]
    colors = [
        THEME["critical_red"] if float(v) > 0 else THEME["normal_green"]
        for v in df[value_key]
    ] if value_key == "shap_value" else THEME["accent_cyan"]

    fig = go.Figure(
        go.Bar(
            x=df[value_key],
            y=df["feature"],
            orientation="h",
            marker=dict(color=colors),
        )
    )
    fig.update_layout(
        **PLOTLY_LAYOUT_BASE,
        title=title,
        xaxis=dict(gridcolor=THEME["border"], title="SHAP Contribution"),
        yaxis=dict(gridcolor=THEME["border"]),
        height=360,
    )
    return fig
